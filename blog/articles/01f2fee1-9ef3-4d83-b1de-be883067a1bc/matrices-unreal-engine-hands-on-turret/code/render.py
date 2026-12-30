"""Builds the turret rig in a real level and takes engine screenshots of it."""
import sys, os, math, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
import unreal
from mlib import *

SHOTS = os.path.abspath(os.path.join(HERE, "..", "out", "shots")).replace("\\", "/")
os.makedirs(SHOTS, exist_ok=True)
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
MESH = {n: unreal.load_asset(f"/Engine/BasicShapes/{n}") for n in ("Cube", "Cylinder", "Sphere", "Cone")}
BASE = unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
_mats = {}

def material(name, rgb):
    if name not in _mats:
        path = f"/Game/Mats/MI_{name}"
        mi = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(
            f"MI_{name}", "/Game/Mats", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        unreal.MaterialEditingLibrary.set_material_instance_parent(mi, BASE)
        unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*rgb, 1))
        _mats[name] = mi
    return _mats[name]

def actor(label, parent=None, t=None, mesh=None, mat_=None, folder=None):
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0))
    a.set_actor_label(label)
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    if mesh:
        c.set_static_mesh(MESH[mesh])
        c.set_material(0, mat_)
    if parent:
        r = unreal.AttachmentRule.KEEP_RELATIVE
        a.attach_to_actor(parent, "", r, r, r, False)
    if t is not None:
        a.set_actor_relative_transform(t, False, False)
    return a

def rod(label, a, b, radius, m, parent=None):
    """A cylinder from world point a to world point b (engine cylinder is 100 cm tall along Z)."""
    d = [b[i] - a[i] for i in range(3)]
    n = math.sqrt(sum(x * x for x in d))
    mid = [(a[i] + b[i]) / 2 for i in range(3)]
    r = actor(label, mesh="Cylinder", mat_=m)
    r.set_actor_location(V(*mid), False, False)
    r.set_actor_rotation(unreal.MathLibrary.make_rot_from_z(V(*d)), False)
    r.set_actor_scale3d(V(radius / 50, radius / 50, n / 100))
    if parent:
        k = unreal.AttachmentRule.KEEP_WORLD
        r.attach_to_actor(parent, "", k, k, k, False)
    return r

def axes(pivot, length, radius=2.5):
    p = pivot.get_actor_location()
    o = (p.x, p.y, p.z)
    fwd, right, up = pivot.get_actor_forward_vector(), pivot.get_actor_right_vector(), pivot.get_actor_up_vector()
    for n, v, col in (("X", fwd, (0.9, 0.02, 0.02)), ("Y", right, (0.02, 0.7, 0.05)), ("Z", up, (0.02, 0.1, 0.9))):
        end = (o[0] + v.x * length, o[1] + v.y * length, o[2] + v.z * length)
        rod(f"Axis{n}_{pivot.get_actor_label()}", o, end, radius, material("Axis" + n, col), pivot)

def camera(label, pos, look_at, fov=50.0):
    cam = actors.spawn_actor_from_class(unreal.CameraActor, V(*pos))
    cam.set_actor_label(label)
    cam.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(V(*pos), V(*look_at)), False)
    cc = cam.camera_component
    cc.set_editor_property("field_of_view", fov)
    cc.set_editor_property("constrain_aspect_ratio", True)
    return cam

def build():
    levels.new_level_from_template("/Game/Maps/Lab_%d" % os.getpid(), "/Engine/Maps/Templates/Template_Default")
    s = {}
    olive = material("Hull", (0.10, 0.16, 0.09)); steel = material("Turret", (0.16, 0.24, 0.13))
    dark = material("Barrel", (0.05, 0.06, 0.07))
    s["hull"] = actor("Hull_Pivot", t=xf((1000, 500, 0), yaw=90))
    s["turret"] = actor("Turret_Pivot", s["hull"], xf((0, 0, 120), yaw=-30))
    s["barrel"] = actor("Barrel_Pivot", s["turret"], xf((80, 0, 20), pitch=10))
    s["muzzle"] = actor("Muzzle", s["barrel"], xf((200, 0, 0)))
    # Visual meshes are leaf children: their non-uniform scale never reaches a pivot.
    actor("SM_HullBody", s["hull"], xf((0, 0, 60), scale=(3.6, 2.2, 0.8)), "Cube", olive)
    for side in (-1, 1):
        actor(f"SM_Track{'L' if side < 0 else 'R'}", s["hull"], xf((0, side * 135, 35), scale=(4.2, 0.5, 0.6)), "Cube", dark)
    actor("SM_TurretBody", s["turret"], xf((0, 0, 20), scale=(1.7, 1.5, 0.7)), "Cube", steel)
    actor("SM_BarrelTube", s["barrel"], unreal.Transform(V(100, 0, 0), rot(pitch=-90), V(0.18, 0.18, 2.0)), "Cylinder", dark)
    return s

def pose(s, yaw, pitch):
    s["turret"].set_actor_relative_rotation(rot(yaw=yaw), False, False)
    s["barrel"].set_actor_relative_rotation(rot(pitch=pitch), False, False)

TARGET = (400.0, 1800.0, 450.0)

def aim(hull_t):
    base = mul(mat(xf((0, 0, 120))), mat(hull_t))
    x, y, z = inv_point(base, TARGET)
    return math.degrees(math.atan2(y, x)), math.degrees(math.atan2(z - 20.0, math.hypot(x, y) - 80.0))

steps = []   # (name, setup function)
state = {}

def scene_axes():
    s = build(); state["s"] = s
    # Skeleton view: hide the body meshes and draw each pivot's axes and the parent links.
    body = [a for a in actors.get_all_level_actors() if a.get_actor_label().startswith("SM_")]
    for a in body:
        a.set_is_temporarily_hidden_in_editor(True)
        a.set_actor_hidden_in_game(True)
        a.static_mesh_component.set_visibility(False)
    chain = ("hull", "turret", "barrel", "muzzle")
    for k, n in zip(chain, (90, 70, 55, 45)):
        axes(s[k], n, 3.0)
    for a_, b_ in zip(chain, chain[1:]):
        pa, pb = s[a_].get_actor_location(), s[b_].get_actor_location()
        rod(f"Link_{b_}", (pa.x, pa.y, pa.z), (pb.x, pb.y, pb.z), 1.2, material("Fire", (1.0, 0.55, 0.0)))
    state["cam"] = camera("Cam_Rig", (1610, 610, 330), (1040, 650, 100), 50)

def scene_aim():
    s = state["s"]
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith("SM_"):
            a.set_is_temporarily_hidden_in_editor(False)
            a.set_actor_hidden_in_game(False)
            a.static_mesh_component.set_visibility(True)
        if a.get_actor_label().startswith("Link_"):
            actors.destroy_actor(a)
    y, p = aim(xf((1000, 500, 0), yaw=90))
    pose(s, y, p)
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith("Axis"):
            actors.destroy_actor(a)
    actor("Target", t=xf(TARGET, scale=(0.9, 0.9, 0.9)), mesh="Sphere", mat_=material("Target", (0.9, 0.05, 0.02)))
    m = s["muzzle"].get_actor_location()
    rod("LineOfFire", (m.x, m.y, m.z), TARGET, 3.0, material("Fire", (1.0, 0.55, 0.0)))
    state["cam"] = camera("Cam_Aim", (2550, 750, 900), (700, 1080, 200), 50)

def scene_order():
    for a in actors.get_all_level_actors():
        if a.get_actor_label() in ("Target", "LineOfFire"):
            actors.destroy_actor(a)
    pose(state["s"], -30, 10)
    ht, tt, bt = mat(xf((1000, 500, 0), yaw=90)), mat(xf((0, 0, 120), yaw=-30)), mat(xf((80, 0, 20), pitch=10))
    good = point(mul(mul(bt, tt), ht), (200, 0, 0))
    bad = point(mul(mul(ht, tt), bt), (200, 0, 0))
    actor("Right_Order", t=xf(good, scale=(0.35, 0.35, 0.35)), mesh="Sphere", mat_=material("Right", (0.0, 0.8, 0.9)))
    actor("Reverse_Order", t=xf(bad, scale=(0.6, 0.6, 0.6)), mesh="Sphere", mat_=material("Wrong", (0.9, 0.0, 0.6)))
    rod("Gap", good, bad, 2.0, material("Wrong", (0.9, 0.0, 0.6)))
    state["cam"] = camera("Cam_Order", (2250, -80, 800), (1100, 500, 190), 50)

def scene_shear():
    for a in actors.get_all_level_actors():
        if isinstance(a, unreal.StaticMeshActor) and a.get_actor_label() != "Floor":
            actors.destroy_actor(a)
    parent = actor("ScaledParent", t=xf(scale=(2, 1, 1)))
    child = actor("RotatedChild", parent, xf((100, 0, 0), yaw=45))
    tip = actor("Tip", child, xf((100, 0, 0)))
    engine = tip.get_actor_location()
    true = point(mul(mat(xf((100, 0, 0), yaw=45)), mat(xf(scale=(2, 1, 1)))), (100, 0, 0))
    z = 20.0
    for name, q, col in (("Engine_FTransform", (engine.x, engine.y), (0.0, 0.8, 0.9)), ("FMatrix_product", (true[0], true[1]), (0.9, 0.0, 0.6))):
        actor(name, t=xf((q[0], q[1], z), scale=(0.2, 0.2, 0.2)), mesh="Sphere", mat_=material(name, col))
        rod("Rod_" + name, (200, 0, z), (q[0], q[1], z), 3.0, material(name, col))
    rod("Rod_Parent", (0, 0, z), (200, 0, z), 3.0, material("Fire", (1.0, 0.55, 0.0)))
    state["cam"] = camera("Cam_Shear", (210, 60, 560), (210, 61, 0), 50)

SCENES = [("01_rig_axes", scene_axes), ("02_aim", scene_aim), ("03_order", scene_order), ("04_shear", scene_shear)]
i, wait, task, handle = 0, 600, None, None

def tick(dt):
    global i, wait, task
    try:
        if wait > 0:
            wait -= 1; return
        if task is None:
            if i == len(SCENES):
                unreal.unregister_slate_post_tick_callback(handle)
                open(SHOTS + "/done.txt", "w").write("ok")
                unreal.SystemLibrary.quit_editor(); return
            if not state.get("built_" + str(i)):
                SCENES[i][1](); state["built_" + str(i)] = True; wait = 400; return
            task = unreal.AutomationLibrary.take_high_res_screenshot(1920, 1080, f"{SHOTS}/{SCENES[i][0]}.png", camera=state["cam"])
            wait = 60
        elif task.is_task_done():
            task = None; i += 1; wait = 60
    except Exception:
        open(SHOTS + "/error.txt", "w").write(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

handle = unreal.register_slate_post_tick_callback(tick)
