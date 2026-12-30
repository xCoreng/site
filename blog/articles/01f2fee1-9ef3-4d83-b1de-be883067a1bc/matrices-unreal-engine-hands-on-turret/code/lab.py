"""xCoreng matrix lab: turret on a vehicle, checked against the engine itself."""
import sys, os, json, math
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import unreal
from mlib import *

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "lab_results.json")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
res = {"engine": unreal.SystemLibrary.get_engine_version()}
dist = lambda a, b: math.dist(a, b)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

def spawn(label, parent=None, t=None):
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0))
    a.set_actor_label(label)
    a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    if parent:
        r = unreal.AttachmentRule.KEEP_RELATIVE
        a.attach_to_actor(parent, "", r, r, r, False)
    if t is not None:
        a.set_actor_relative_transform(t, False, False)
    return a

def loc(a):
    p = a.get_actor_location()
    return (p.x, p.y, p.z)

# 0. Axis and sign conventions, asked of the engine
res["signs"] = {
    "yaw_90_applied_to_X": point(mat(xf(yaw=90)), (1, 0, 0)),
    "pitch_90_applied_to_X": point(mat(xf(pitch=90)), (1, 0, 0)),
    "matrix_rows_yaw_90": rows(mat(xf(yaw=90))),
}

# 1. The chain: hull, turret, barrel, muzzle
hull_t = xf((1000, 500, 0), yaw=90)
turret_t = xf((0, 0, 120), yaw=-30)
barrel_t = xf((80, 0, 20), pitch=10)
MUZZLE = (200, 0, 0)
H, T, B = mat(hull_t), mat(turret_t), mat(barrel_t)
world = mul(mul(B, T), H)
res["matrices"] = {"barrel_local": rows(B), "turret_local": rows(T), "hull": rows(H), "barrel_world": rows(world),
                   "turret_world": rows(mul(T, H))}

hull = spawn("Hull", t=hull_t)
turret = spawn("Turret", hull, turret_t)
barrel = spawn("Barrel", turret, barrel_t)
muzzle = spawn("Muzzle", barrel, xf(MUZZLE))

p_matrix = point(world, MUZZLE)
p_engine = loc(muzzle)
p_ftransform = barrel_t.multiply(turret_t).multiply(hull_t).transform_location(V(*MUZZLE))
p_wrong = point(mul(mul(H, T), B), MUZZLE)
res["muzzle"] = {
    "by_fmatrix": p_matrix,
    "by_attached_actor": p_engine,
    "by_ftransform": (p_ftransform.x, p_ftransform.y, p_ftransform.z),
    "error_matrix_vs_actor_cm": dist(p_matrix, p_engine),
    "error_ftransform_vs_actor_cm": dist((p_ftransform.x, p_ftransform.y, p_ftransform.z), p_engine),
    "reverse_order": p_wrong,
    "reverse_order_miss_cm": dist(p_wrong, p_engine),
}

# 2. Aim with the inverse
def aim(hull_t, target):
    base = mul(mat(xf((0, 0, 120))), mat(hull_t))      # turret pivot, before its own yaw
    x, y, z = inv_point(base, target)                  # target in turret space
    yaw = math.degrees(math.atan2(y, x))
    horizontal = math.hypot(x, y)
    pitch = math.degrees(math.atan2(z - 20.0, horizontal - 80.0))
    return yaw, pitch, (x, y, z)

def miss_distance(target):
    a = loc(barrel); b = loc(muzzle)
    d = [b[i] - a[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in d)); d = [c / n for c in d]
    w = [target[i] - a[i] for i in range(3)]
    s = sum(w[i] * d[i] for i in range(3))
    if s < math.dist(a, b):        # behind the barrel, or short of the muzzle: not a hit
        return float("inf")
    return math.dist(target, [a[i] + s * d[i] for i in range(3)])

TARGET = (400.0, 1800.0, 450.0)
yaw, pitch, local = aim(hull_t, TARGET)
turret.set_actor_relative_rotation(rot(yaw=yaw), False, False)
barrel.set_actor_relative_rotation(rot(pitch=pitch), False, False)
res["aim"] = {"target": TARGET, "target_in_turret_space": local, "yaw_deg": yaw, "pitch_deg": pitch,
              "miss_of_barrel_line_cm": miss_distance(TARGET), "muzzle_after_aim": loc(muzzle)}

# 3. Drive the vehicle along an arc and re-aim at every step
worst = 0.0; samples = []
for i in range(361):
    a = math.radians(i)
    ht = xf((1000 + 600 * math.cos(a), 500 + 600 * math.sin(a), 0), yaw=i + 90)
    hull.set_actor_transform(ht, False, False)
    y_, p_, _ = aim(ht, TARGET)
    turret.set_actor_relative_rotation(rot(yaw=y_), False, False)
    barrel.set_actor_relative_rotation(rot(pitch=p_), False, False)
    e = miss_distance(TARGET); worst = max(worst, e)
    if i % 45 == 0:
        samples.append({"step_deg": i, "yaw": y_, "pitch": p_, "miss_cm": e})
res["drive"] = {"steps": 361, "worst_miss_cm": worst, "samples": samples}

# 4. Trap: non-uniform parent scale with a rotated child
parent_t = xf(scale=(2, 1, 1)); child_t = xf((100, 0, 0), yaw=45); tip = (100, 0, 0)
parent = spawn("ScaledParent", t=parent_t)
child = spawn("RotatedChild", parent, child_t)
probe = spawn("Tip", child, xf(tip))
by_m = point(mul(mat(child_t), mat(parent_t)), tip)
ft = child_t.multiply(parent_t).transform_location(V(*tip))
res["shear"] = {"by_fmatrix": by_m, "by_ftransform": (ft.x, ft.y, ft.z), "by_attached_actor": loc(probe),
                "gap_cm": dist(by_m, loc(probe))}

# Other child rotations under the same scaled parent: which ones separate the two answers?
res["shear_cases"] = {}
for name, child_case, tip_case in (("roll_45", xf((100, 0, 0), roll=45), (0, 100, 0)),
                                   ("yaw_180", xf((100, 0, 0), yaw=180), tip),
                                   ("yaw_90", xf((100, 0, 0), yaw=90), tip)):
    c = spawn("Child_" + name, parent, child_case)
    end = spawn("Tip_" + name, c, xf(tip_case))
    product = point(mul(mat(child_case), mat(parent_t)), tip_case)
    res["shear_cases"][name] = {"by_fmatrix": product, "by_attached_actor": loc(end), "gap_cm": dist(product, loc(end))}

# 5. FTransform inverse under non-uniform scale
s = xf((10, 20, 30), yaw=45, scale=(2, 1, 1)); p = (100, 50, 0)
q = s.transform_location(V(*p))
back_t = s.inverse_transform_location(q)
inv_t = s.inverse().transform_location(q)
m = mat(s)
res["inverse_scale"] = {
    "start": p,
    "inverse_transform_location": (back_t.x, back_t.y, back_t.z),
    "Inverse_then_transform": (inv_t.x, inv_t.y, inv_t.z),
    "matrix_inverse": inv_point(m, (q.x, q.y, q.z)),
}
json.dump(res, open(OUT, "w"), indent=1)
unreal.log("XCORENG_LAB_DONE")
