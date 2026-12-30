"""Shared helpers: the turret rig built from Unreal FTransform and FMatrix (row vectors)."""
import unreal

V = unreal.Vector
M = unreal.MathLibrary

def rot(pitch=0.0, yaw=0.0, roll=0.0):
    # Python constructor order is (roll, pitch, yaw), so always pass keywords.
    return unreal.Rotator(pitch=pitch, yaw=yaw, roll=roll)

def xf(loc=(0, 0, 0), pitch=0.0, yaw=0.0, scale=(1, 1, 1), roll=0.0):
    return unreal.Transform(location=V(*loc), rotation=rot(pitch, yaw, roll), scale=V(*scale))

def mat(t):
    return M.conv_transform_to_matrix(t)

def mul(a, b):
    return M.multiply_matrix_matrix(a, b)

def point(m, p):
    r = M.matrix_transform_position(m, V(*p))
    return (r.x, r.y, r.z)

def inv_point(m, p):
    r = M.matrix_inverse_transform_position(m, V(*p))
    return (r.x, r.y, r.z)

def rows(m):
    return [[p.x, p.y, p.z, p.w] for p in (m.x_plane, m.y_plane, m.z_plane, m.w_plane)]
