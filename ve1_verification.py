import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from pathlib import Path

# ------------------------------------------------------------
# VE-1: 100 ft x 60 ft diaphragm, 5 ft square mesh
# Units: geometry in inches, force in kips, displacement in inches
# ------------------------------------------------------------

Lx, Ly, H = 100.0, 60.0, 5.0
nx, ny = int(Lx/H), int(Ly/H)

xs = np.linspace(0, Lx*12, nx+1)
ys = np.linspace(0, Ly*12, ny+1)
nn = (nx+1)*(ny+1)
ndof = 2*nn

def node(i, j):
    return j*(nx+1)+i

coords = np.array([(x, y) for y in ys for x in xs], dtype=float)

# Membrane rigidities, converted from kip/ft to kip/in.
EAx = 2900.0/12.0
EAy = 13920.0/12.0
Ghat = (12.0*30.0)/12.0

D = np.diag([EAx, EAy, Ghat])

rows, cols, vals = [], [], []
F = np.zeros(ndof)

def add_matrix(dofs, ke):
    for a, da in enumerate(dofs):
        for b, db in enumerate(dofs):
            rows.append(da)
            cols.append(db)
            vals.append(ke[a, b])

# ------------------------------------------------------------
# Four-node bilinear membrane element, 2x2 Gauss integration
# ------------------------------------------------------------

g = 1.0/np.sqrt(3.0)
gauss = [(-g,-g), (g,-g), (g,g), (-g,g)]

element_ids = []

for j in range(ny):
    for i in range(nx):
        ns = [
            node(i,j), node(i+1,j),
            node(i+1,j+1), node(i,j+1)
        ]
        element_ids.append(ns)

        xy = coords[ns]
        dofs = [d for n in ns for d in (2*n, 2*n+1)]
        ke = np.zeros((8,8))

        for xi, eta in gauss:
            dN_nat = 0.25*np.array([
                [-(1-eta), -(1-xi)],
                [ (1-eta), -(1+xi)],
                [ (1+eta),  (1+xi)],
                [-(1+eta),  (1-xi)]
            ])

            J = dN_nat.T @ xy
            detJ = np.linalg.det(J)
            dN_xy = dN_nat @ np.linalg.inv(J)

            B = np.zeros((3,8))
            for a in range(4):
                dx, dy = dN_xy[a]
                B[0,2*a]   = dx
                B[1,2*a+1] = dy
                B[2,2*a]   = dy
                B[2,2*a+1] = dx

            ke += B.T @ D @ B * detJ

        add_matrix(dofs, ke)

# ------------------------------------------------------------
# Perimeter chord bars: A=3 in^2, E=29,000 ksi
# Each boundary segment is a two-node bar.
# ------------------------------------------------------------

A_chord = 3.0
E = 29000.0

chord_segments = []
for i in range(nx):
    chord_segments.append((node(i,0), node(i+1,0)))
    chord_segments.append((node(i,ny), node(i+1,ny)))
for j in range(ny):
    chord_segments.append((node(0,j), node(0,j+1)))
    chord_segments.append((node(nx,j), node(nx,j+1)))

for n1, n2 in chord_segments:
    delta = coords[n2] - coords[n1]
    length = np.linalg.norm(delta)
    c, s = delta/length
    k = E*A_chord/length
    ke = k*np.array([
        [ c*c, c*s, -c*c, -c*s],
        [ c*s, s*s, -c*s, -s*s],
        [-c*c,-c*s,  c*c,  c*s],
        [-c*s,-s*s,  c*s,  s*s]
    ])
    dofs = [2*n1,2*n1+1,2*n2,2*n2+1]
    add_matrix(dofs, ke)

# ------------------------------------------------------------
# Twelve pier springs, nearest mesh node.
# X-resisting piers: four at each y=0 and y=60.
# Y-resisting piers: two at each x=0 and x=100.
# ------------------------------------------------------------

spring_k = 500.0
springs = []

def nearest_node(x_ft, y_ft):
    target = np.array([x_ft*12, y_ft*12])
    return int(np.argmin(np.sum((coords-target)**2, axis=1)))

for y in (0.0, 60.0):
    for x in (12.5, 37.5, 62.5, 87.5):
        springs.append((nearest_node(x,y), 0, spring_k, "X"))

for x in (0.0, 100.0):
    for y in (15.0, 45.0):
        springs.append((nearest_node(x,y), 1, spring_k, "Y"))

for n, direction, k, label in springs:
    dof = 2*n + direction
    rows.append(dof)
    cols.append(dof)
    vals.append(k)

# ------------------------------------------------------------
# Consistent uniform line loads:
# y=0: inward +Y, 0.50 kip/ft
# y=60: inward -Y, 0.30 kip/ft
# ------------------------------------------------------------

def add_edge_load(n1, n2, q_kip_per_ft):
    length_ft = np.linalg.norm(coords[n2]-coords[n1])/12.0
    nodal_force = q_kip_per_ft*length_ft/2.0
    F[2*n1+1] += nodal_force
    F[2*n2+1] += nodal_force

for i in range(nx):
    add_edge_load(node(i,0), node(i+1,0), 0.50)
    add_edge_load(node(i,ny), node(i+1,ny), -0.30)

# ------------------------------------------------------------
# Assemble and solve
# ------------------------------------------------------------

K = coo_matrix((vals,(rows,cols)),shape=(ndof,ndof)).tocsr()
u = spsolve(K,F)

if not np.all(np.isfinite(u)):
    raise RuntimeError("Solver returned non-finite displacements.")

residual = np.linalg.norm(K@u-F)
relative_residual = residual/max(np.linalg.norm(F),1e-12)

# ------------------------------------------------------------
# Support reactions
# ------------------------------------------------------------

rx_x0 = rx_x100 = 0.0
ry_total = 0.0

for n, direction, k, label in springs:
    reaction = k*u[2*n+direction]
    if label == "Y":
        ry_total += reaction
        if abs(coords[n,0]) < 1e-8:
            rx_x0 += reaction
        else:
            rx_x100 += reaction

# ------------------------------------------------------------
# Element-center unit shear recovery
# ------------------------------------------------------------

max_unit_shear = 0.0

for ns in element_ids:
    xy = coords[ns]
    dofs = [d for n in ns for d in (2*n,2*n+1)]
    ue = u[dofs]

    dN_nat = 0.25*np.array([
        [-1,-1], [1,-1], [1,1], [-1,1]
    ])
    J = dN_nat.T @ xy
    dN_xy = dN_nat @ np.linalg.inv(J)

    B = np.zeros((3,8))
    for a in range(4):
        dx,dy = dN_xy[a]
        B[0,2*a] = dx
        B[1,2*a+1] = dy
        B[2,2*a] = dy
        B[2,2*a+1] = dx

    gamma = (B@ue)[2]
    shear_plf = abs(Ghat*gamma)*12000.0
    max_unit_shear = max(max_unit_shear,shear_plf)

# ------------------------------------------------------------
# Chord axial forces
# ------------------------------------------------------------

chord_forces = []
for n1,n2 in chord_segments:
    delta = coords[n2]-coords[n1]
    length = np.linalg.norm(delta)
    c,s = delta/length
    extension = np.dot(
        np.array([-c,-s,c,s]),
        u[[2*n1,2*n1+1,2*n2,2*n2+1]]
    )
    chord_forces.append(E*A_chord/length*extension)

max_chord_force = max(abs(x) for x in chord_forces)
max_y_displacement = max(abs(u[1::2]))

print("\n========== VE-1 VERIFICATION ==========")
print(f"Mesh elements:                 {len(element_ids)}")
print(f"Mesh nodes:                    {nn}")
print(f"Applied resultant Y:           {F[1::2].sum():.4f} kip")
print(f"Y reaction at x=0:             {rx_x0:.4f} kip")
print(f"Y reaction at x=100:           {rx_x100:.4f} kip")
print(f"Total Y spring reaction:       {ry_total:.4f} kip")
print(f"Maximum unit shear:            {max_unit_shear:.4f} plf")
print(f"Maximum chord bar force:       {max_chord_force:.4f} kip")
print(f"Maximum Y displacement:        {max_y_displacement:.6f} in")
print(f"Relative equilibrium residual: {relative_residual:.3e}")

print("\n========== REFERENCE COMPARISON ==========")
checks = [
    ("Elements",len(element_ids),240,0.0),
    ("Nodes",nn,273,0.0),
    ("Applied Y resultant",F[1::2].sum(),20.0,0.01),
    ("Reaction x=0",rx_x0,10.0,0.05),
    ("Reaction x=100",rx_x100,10.0,0.05),
    ("Maximum unit shear",max_unit_shear,185.2,2.0),
    ("Maximum chord force",max_chord_force,2.57,0.05),
    ("Maximum Y displacement",max_y_displacement,0.1669,0.005),
]
for name,actual,expected,tol in checks:
    passed = abs(actual-expected) <= tol
    print(f"{name:<28} actual={actual:>12.5f} expected={expected:>10.5f} "
          f"{'PASS' if passed else 'CHECK'}")

print("\nSolver residual:", "PASS" if relative_residual < 1e-8 else "CHECK")

