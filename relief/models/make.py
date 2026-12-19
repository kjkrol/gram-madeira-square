# The island's models, made in Blender and written beside this file, a Blender unit a metre of
# life, each standing on the middle of its foot at the origin and looking out of the front view
# (-Y):
#   blender -b --python relief/models/make.py
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))


def linear(byte):
    c = byte / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


# the clips' tracks muted, so the file stands as it was modelled and not as its last clip starts;
# in parts, a .gltf with its data and its images beside it, where parts says
def export(name, parts=False):
    for o in bpy.data.objects:
        if o.animation_data:
            for track in o.animation_data.nla_tracks:
                track.mute = True
    bpy.context.scene.frame_set(1)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, name + (".gltf" if parts else ".glb")),
                              export_format="GLTF_SEPARATE" if parts else "GLB",
                              export_yup=True, export_vertex_color="ACTIVE",
                              export_animation_mode="ACTIONS", export_frame_range=False)


# the frames a second the clips are keyed at
FPS = 24


# what was made since the objects before hangs on the bone of that name, whole
def hang(bone, before):
    for o in bpy.data.objects:
        if o.type == "MESH" and o not in before and not o.vertex_groups:
            o.vertex_groups.new(name=bone).add(range(len(o.data.vertices)), 1.0, "REPLACE")


# the scene's meshes joined into one on a skeleton of bones, each (name, head, tail, parent or
# None), its bones' own x the world's or its other way, so a swing about it is a swing ahead
def rigged(name, bones):
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    body = bpy.context.active_object
    body.name = name
    bpy.ops.object.armature_add(location=(0, 0, 0))
    arm = bpy.context.active_object
    arm.name = name + " bones"
    bpy.ops.object.mode_set(mode="EDIT")
    made = arm.data.edit_bones
    made.remove(made[0])
    for bone, head, tail, parent in bones:
        b = made.new(bone)
        b.head, b.tail = head, tail
        b.align_roll((0, -1, 0))
        if parent:
            b.parent = made[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    body.parent = arm
    body.modifiers.new("bones", "ARMATURE").object = arm
    for b in arm.pose.bones:
        b.rotation_mode = "XYZ"
    return arm


# a clip of that name on the skeleton arm: keys of {bone: [(seconds, (x, y, z) degrees)]},
# kept beside its other clips
def clip(arm, name, keys):
    if not arm.animation_data:
        arm.animation_data_create()
    action = bpy.data.actions.new(name)
    arm.animation_data.action = action
    for bone, turns in keys.items():
        b = arm.pose.bones[bone] if arm.type == "ARMATURE" else arm
        for at, turn in turns:
            b.rotation_euler = [math.radians(t) for t in turn]
            b.keyframe_insert("rotation_euler", frame=1 + round(at * FPS))
    for curve in fcurves(action):
        for k in curve.keyframe_points:
            k.interpolation = "LINEAR"
    track = arm.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, 1, action)
    arm.animation_data.action = None
    for bone in keys:
        b = arm.pose.bones[bone] if arm.type == "ARMATURE" else arm
        b.rotation_euler = (0, 0, 0)


# what was made since the objects before, joined into one thing that turns about at
def turning(name, before, at):
    made = [o for o in bpy.data.objects if o.type == "MESH" and o not in before]
    bpy.ops.object.select_all(action="DESELECT")
    for o in made:
        o.select_set(True)
    bpy.context.view_layer.objects.active = made[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = name
    bpy.context.scene.cursor.location = at
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    return o


def fcurves(action):
    if hasattr(action, "fcurves") and len(action.fcurves):
        return list(action.fcurves)
    out = []
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                out += list(bag.fcurves)
    return out


# a paint of one colour: as rough as that, 1 matt, and of metal by that share
def paint(name, rgb, glows=False, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    shader = m.node_tree.nodes["Principled BSDF"]
    colour = (linear(rgb[0]), linear(rgb[1]), linear(rgb[2]), 1)
    shader.inputs["Base Color"].default_value = colour
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    if glows:
        shader.inputs["Emission Color"].default_value = colour
        shader.inputs["Emission Strength"].default_value = 1.0
    return m


# an image of rows of (r, g, b, a) bytes, the first row its top, kept in the file
def image(name, rows, data=False):
    h, w = len(rows), len(rows[0])
    img = bpy.data.images.new(name, w, h, alpha=True)
    flat = (np.flipud(np.asarray(rows, dtype=np.float32)) / 255).ravel()
    if data:
        img.colorspace_settings.name = "Non-Color"
    img.pixels = flat
    img.file_format = "PNG"
    img.pack()
    return img


# a material painted from an image of rows of (r, g, b, a) bytes, the first row its top, read
# by its nearest pixel; cut out where its alpha is clear if cut says. Its ways out are bent by
# the normal map bumps, rows alike; it glows with its image if glows says, or with the image
# lit; rough as paint's; read blended between its pixels if blended says
def pictured(name, rows, cut=False, bumps=None, glows=False, rough=0.5, blended=False,
             lit=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = rough
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image(name, rows)
    tex.interpolation = "Linear" if blended else "Closest"
    links.new(tex.outputs["Color"], shader.inputs["Base Color"])
    if cut:
        links.new(tex.outputs["Alpha"], shader.inputs["Alpha"])
    if glows:
        links.new(tex.outputs["Color"], shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = 1.0
    if lit is not None:
        lamp = nodes.new("ShaderNodeTexImage")
        lamp.image = image(name + "-lit", lit)
        lamp.interpolation = tex.interpolation
        links.new(lamp.outputs["Color"], shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = 1.0
        nodes.active = tex
    if bumps:
        bent = nodes.new("ShaderNodeTexImage")
        bent.image = image(name + "-bumps", bumps, data=True)
        bent.interpolation = "Closest"
        normal = nodes.new("ShaderNodeNormalMap")
        links.new(bent.outputs["Color"], normal.inputs["Color"])
        links.new(normal.outputs["Normal"], shader.inputs["Normal"])
    return m


# o painted round: its image so many turns about its own upright and so many rises from its
# foot to its top, each face within the image whole, as a model of several images must be
# painted: one over the image's edge is laid back inside it. Aligned, the image begins at o's
# first point, so the sides of a post as many as a multiple of its turns each end on an edge
def wrapped(o, turns=1, rises=1, aligned=False):
    mesh = o.data
    layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    low = min(v.co.z for v in mesh.vertices)
    high = max(v.co.z for v in mesh.vertices)
    first = mesh.vertices[0].co
    zero = math.atan2(first.y, first.x) if aligned else -math.pi
    for poly in mesh.polygons:
        us = []
        for loop in poly.loop_indices:
            v = mesh.vertices[mesh.loops[loop].vertex_index].co
            u = (math.atan2(v.y, v.x) - zero) / (2 * math.pi) % 1
            us.append(0 if u > 1 - 1e-6 else u)
        over = max(us) - min(us) > 0.5
        at = []
        for loop, u in zip(poly.loop_indices, us):
            v = mesh.vertices[mesh.loops[loop].vertex_index].co
            if over and u < 0.5:
                u += 1
            at.append((u * turns, (v.z - low) / max(high - low, 1e-6) * rises))
        # an end of a post, which runs all the way round, takes the image once
        wide = max(max(p[0] for p in at) - min(p[0] for p in at), 1)
        at = [(p[0] / wide, p[1]) for p in at]
        off = []
        for k in range(2):
            base = math.floor(min(p[k] for p in at) + 1e-6)
            off.append(-base - max(max(p[k] for p in at) - base - 1, 0))
        for loop, p in zip(poly.loop_indices, at):
            layer.data[loop].uv = (p[0] + off[0], p[1] + off[1])
    return o


def done(mat, turn=None):
    o = bpy.context.active_object
    if turn:
        o.rotation_euler = turn
    o.data.materials.append(mat)
    return o


def box(at, size, mat, turn=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    bpy.context.active_object.scale = size
    return done(mat, turn)


# the meshes made since those before joined into one object of that name, its origin at at
def joined(name, before, at=(0, 0, 0)):
    made = [o for o in bpy.data.objects if o.type == "MESH" and o not in before]
    bpy.ops.object.select_all(action="DESELECT")
    for o in made:
        o.select_set(True)
    bpy.context.view_layer.objects.active = made[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = name
    bpy.context.scene.cursor.location = at
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    return o


# o hung on the object on, where it lies
def hung(o, on):
    bpy.context.view_layer.update()
    o.parent = on
    o.matrix_parent_inverse = on.matrix_world.inverted()
    return o


# a point the model rests on the ground by: of the model whole on its root, the tip a part
# hung on the model comes down on, about its own origin, on that part
def rest(name, at, on):
    bpy.ops.object.empty_add(location=at)
    o = bpy.context.active_object
    o.name = "rest." + name
    return hung(o, on)


# a round post from the height low to high about (x, y), its radius foot below and tip above
def post(x, y, low, high, foot, tip, mat, sides=10):
    bpy.ops.mesh.primitive_cone_add(vertices=sides, radius1=foot, radius2=tip,
                                    depth=high - low, location=(x, y, (low + high) / 2))
    return done(mat)


# a round bar along a line, lying or leaning
def bar(at, long, radius, mat, turn, sides=8, tip=None):
    bpy.ops.mesh.primitive_cone_add(vertices=sides, radius1=radius,
                                    radius2=radius if tip is None else tip, depth=long,
                                    location=at)
    return done(mat, turn)


def ball(at, radius, mat, squash=(1, 1, 1), detail=2, smooth=True):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=detail, radius=radius, location=at)
    o = done(mat)
    o.scale = squash
    if smooth:
        bpy.ops.object.shade_smooth()
    return o


# a globe of many faces, smooth, where a ball is a few
def globe(at, radius, mat, squash=(1, 1, 1), segments=48, rings=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=radius,
                                         location=at)
    o = done(mat)
    o.scale = squash
    bpy.ops.object.shade_smooth()
    return o


# a ring lying level about (0, 0) at the height z, round in its section, smooth
def ring(z, radius, thick, mat, segments=64, sides=16):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=thick,
                                     major_segments=segments, minor_segments=sides,
                                     location=(0, 0, z))
    o = done(mat)
    bpy.ops.object.shade_smooth()
    return o


# every face of the box o painted from the whole of its image
def faced(o):
    corners = [(0, 0), (1, 0), (1, 1), (0, 1)]
    uv = o.data.uv_layers.active.data
    for poly in o.data.polygons:
        for k, loop in enumerate(poly.loop_indices):
            uv[loop].uv = corners[k % 4]
    return o


# o's upright faces each painted with its image whole, the image's up the face's and its left
# the face's seen from outside
def fronted(o):
    mesh = o.data
    layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        n = poly.normal
        at = []
        for loop in poly.loop_indices:
            v = mesh.vertices[mesh.loops[loop].vertex_index].co
            at.append((v.x, v.y) if abs(n.z) > 0.9 else (v.y * n.x - v.x * n.y, v.z))
        for loop, p in zip(poly.loop_indices, at):
            uv = []
            for k in range(2):
                low, high = min(q[k] for q in at), max(q[k] for q in at)
                uv.append((p[k] - low) / max(high - low, 1e-6))
            layer.data[loop].uv = uv
    return o


# o's points moved about by as much, the same every run
def rough(o, by, seed):
    rng = random.Random(seed)
    for v in o.data.vertices:
        v.co.x += rng.uniform(-by, by)
        v.co.y += rng.uniform(-by, by)
        v.co.z += rng.uniform(-by, by)
    return o


# o's corners shaded by tone(point, way out) of the point of o each is at, 0 dark to 1 its paint
def toned(o, tone):
    mesh = o.data
    attr = mesh.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
    mesh.color_attributes.active_color = attr
    for poly in mesh.polygons:
        for loop in poly.loop_indices:
            v = mesh.vertices[mesh.loops[loop].vertex_index]
            t = max(0.0, min(1.0, tone(v.co, v.normal)))
            attr.data[loop].color = (t, t, t, 1)
    return o


# a mesh of points and faces of its own
def shaped(name, points, faces, mat, uvs=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    if uvs:
        layer = mesh.uv_layers.new(name="UVMap")
        for poly in mesh.polygons:
            for k, loop in enumerate(poly.loop_indices):
                layer.data[loop].uv = uvs[poly.index][k]
    mesh.materials.append(mat)
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    return o


QUARTER = math.pi / 2

SKIN = (232, 190, 150)
COAT = (196, 62, 54)
TROUSERS = (58, 70, 110)
LEATHER = (104, 72, 46)
FELT = (70, 86, 60)
IRON = (52, 56, 60)
GLOW = (255, 226, 160)
STONE = (150, 146, 138)
WATER = (40, 70, 96)
TIMBER = (132, 96, 62)
DARK_TIMBER = (92, 66, 44)
TILE = (170, 84, 60)
HAY = (214, 186, 96)
BARK = (96, 72, 50)
OAK_LEAF = (92, 150, 62)
PINE_BARK = (104, 72, 52)
PINE_NEEDLE = (62, 122, 78)
ROCK = (158, 156, 150)
PAINTED = (226, 214, 180)
BRONZE = (176, 124, 62)


# dressed stones in courses with mortar between them, meeting side to side: their picture and
# the normal map of their faces standing out of their joints
def masonry(n=64, courses=4, rgb=None):
    rng = random.Random(5)
    tall = n // courses
    high = [[0.0] * n for _ in range(n)]
    tone = [[0.5] * n for _ in range(n)]
    for c in range(courses):
        x = rng.randrange(tall)
        start = x
        while x < start + n:
            wide = min(rng.choice([tall, tall * 5 // 4, tall * 3 // 2]), start + n - x)
            if start + n - x - wide < tall // 2:
                wide = start + n - x
            shade = rng.uniform(0.74, 1.0)
            lean = rng.uniform(-0.15, 0.15)
            for dy in range(1, tall):
                for dx in range(1, wide):
                    edge = min(dx, wide - dx, dy, tall - dy)
                    px, py = (x + dx) % n, c * tall + dy
                    high[py][px] = min(1.0, edge / 2.5) + lean * (dx / wide - 0.5)
                    tone[py][px] = shade * rng.uniform(0.94, 1.04)
            x += wide
    picture, bumps = [], []
    for y in range(n):
        row, bent = [], []
        for x in range(n):
            row.append((*[min(int(v * tone[y][x]), 255) for v in (rgb or STONE)], 255))
            # up its image a normal map's green; the stones stand 2 pixels out
            across = (high[y][(x + 1) % n] - high[y][(x - 1) % n]) * 1.0
            up = (high[(y - 1) % n][x] - high[(y + 1) % n][x]) * 1.0
            long = math.sqrt(across * across + up * up + 1)
            bent.append((int(128 - 127 * across / long), int(128 - 127 * up / long),
                         int(128 + 127 / long), 255))
        picture.append(row)
        bumps.append(bent)
    return picture, bumps


# o clad in its image, each face of it from where it lies on its own plane, the image so many
# metres across and, where tall says, so many up, its up the face's: as fine everywhere, no
# face read past the image's edge. Faces do not meet in the image, which a picture of leaves or
# of bark does not show
def clad(o, metres, tall=None):
    mesh = o.data
    layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    sx, sy, sz = o.scale
    for poly in mesh.polygons:
        n = poly.normal
        up = (0, 0, 1) if abs(n.z) < 0.9 else (0, 1, 0)
        d = up[0] * n.x + up[1] * n.y + up[2] * n.z
        b = (up[0] - d * n.x, up[1] - d * n.y, up[2] - d * n.z)
        long = math.sqrt(b[0] ** 2 + b[1] ** 2 + b[2] ** 2)
        b = (b[0] / long, b[1] / long, b[2] / long)
        t = (b[1] * n.z - b[2] * n.y, b[2] * n.x - b[0] * n.z, b[0] * n.y - b[1] * n.x)
        at = []
        for loop in poly.loop_indices:
            v = mesh.vertices[mesh.loops[loop].vertex_index].co
            x, y, z = v.x * sx, v.y * sy, v.z * sz
            at.append(((x * t[0] + y * t[1] + z * t[2]) / metres,
                       (x * b[0] + y * b[1] + z * b[2]) / (tall or metres)))
        off = []
        for k in range(2):
            low, high = min(p[k] for p in at), max(p[k] for p in at)
            off.append(-math.floor(low) - max(high - math.floor(low) - 1, 0))
        for loop, p in zip(poly.loop_indices, at):
            layer.data[loop].uv = (p[0] + off[0], p[1] + off[1])
    return o


# half a leaf's width at t along it from its stalk, a share of its length, by its kind
OUTLINES = {
    "oval": lambda t: 0.3 * np.sin(np.pi * t) ** 0.8,
    "lance": lambda t: 0.17 * np.sin(np.pi * t ** 0.8),
    "lobed": lambda t: 0.36 * np.sin(np.pi * t) ** 0.6 * (0.72 + 0.28 * np.cos(7 * np.pi * t)),
    "needle": lambda t: 0.07 + 0 * t,
    "dot": lambda t: 0.5 * np.sqrt(np.sin(np.pi * t)),
}


# drawn is a picture in the making, n pixels a side and clear till painted: leaves laid one
# over another, each throwing its shade on what lies under it; tiled, what is laid over an edge
# comes back in at the edge across
class drawn:
    def __init__(self, n, ground=None, tiled=False):
        self.n, self.tiled = n, tiled
        self.rgb = np.zeros((n, n, 3))
        self.cover = np.zeros((n, n))
        if ground:
            self.rgb[:] = ground
            self.cover[:] = 1

    # rgb laid over the pixels xs, ys by the share cover of each; no rgb, a shade
    def lay(self, xs, ys, cover, rgb=None):
        n = self.n
        if self.tiled:
            xs, ys = xs % n, ys % n
        else:
            on = (xs >= 0) & (xs < n) & (ys >= 0) & (ys < n)
            xs, ys, cover = xs[on], ys[on], cover[on]
            if rgb is not None:
                rgb = rgb[on]
        if rgb is None:
            self.rgb[ys, xs] *= (1 - cover)[..., None]
            return
        under = self.cover[ys, xs]
        self.rgb[ys, xs] = self.rgb[ys, xs] * (1 - cover)[..., None] + rgb * cover[..., None]
        self.cover[ys, xs] = under + cover * (1 - under)

    # a stroke from (x, y) long pixels the way turn, half as wide at t along it as half(t)
    # says, a share of its length: folded along its middle, the half turned to the light
    # lit and the other in its shade, its middle light and its rim dark
    def stroke(self, x, y, long, turn, rgb, half, lit=1.0, shade=0.3):
        r = int(long) + 3
        ys, xs = np.mgrid[-r:r + 1, -r:r + 1]
        xs, ys = xs + int(x), ys + int(y)
        dx, dy = xs + 0.5 - x, ys + 0.5 - y
        ca, sa = math.cos(turn), math.sin(turn)
        t = (dx * ca + dy * sa) / long
        v = dy * ca - dx * sa
        on = (t >= 0) & (t <= 1)
        wide = half(np.clip(t, 0, 1)) * long * on
        cover = np.clip(wide - np.abs(v) + 0.5, 0, 1) * on
        # the light from the upper left
        tone = lit * (0.84 + 0.16 * (v * (0.6 * sa - 0.8 * ca) > 0) + 0.08 * t)
        tone = np.where(np.abs(v) < 0.55, tone * 1.1, tone)
        tone = np.where(wide - np.abs(v) < 1, tone * 0.86, tone)
        if shade:
            self.lay(xs + 1, ys + 2, cover * shade)
        self.lay(xs, ys, cover, np.clip(np.asarray(rgb, float) * tone[..., None], 0, 255))

    def leaf(self, x, y, long, turn, rgb, kind, lit=1.0):
        self.stroke(x, y, long, turn, rgb, OUTLINES[kind], lit)

    # its rows: a clear pixel in the painted ones' mean colour, so none blends to black
    def rows(self):
        cover = np.clip(self.cover, 0, 1)
        rgb = self.rgb / np.maximum(cover, 1e-6)[..., None]
        if (cover <= 0).any() and (cover > 0.5).any():
            rgb[cover <= 0] = rgb[cover > 0.5].mean(axis=0)
        return np.dstack([np.clip(rgb, 0, 255), cover * 255]).astype(np.uint8)


# leaves of a kind over the shade between them, the deep ones dim under the lit, each long a
# share of the picture's side; meeting side to side and top to bottom
def foliage(greens, shade, n=64, kind="oval", long=0.3, seed=3, bears=None):
    rng = random.Random(seed)
    d = drawn(n, shade, tiled=True)
    each = int(5.5 / (long * long * OUTLINES[kind](np.float64(0.5)) / 0.3))
    for lit in (0.66, 0.82, 0.96):
        for _ in range(each // 3 + 1):
            d.leaf(rng.uniform(0, n), rng.uniform(0, n), long * n * rng.uniform(0.8, 1.15),
                   rng.uniform(0, 2 * math.pi), rng.choice(greens), kind,
                   lit * rng.uniform(0.92, 1.1))
    borne(d, rng, bears, n * n // 900)
    return d.rows()


# what a tree bears, blossom or fruit, dotted over the picture d so many times
def borne(d, rng, bears, times):
    for _ in range(times if bears else 0):
        d.leaf(rng.uniform(4, d.n - 4), rng.uniform(4, d.n - 4), 4.5,
               rng.uniform(0, 2 * math.pi), bears, "dot", rng.uniform(0.95, 1.15))


# a bough's end cut out of the clear: twigs fanning from the foot of the picture's middle, a
# leaf of the kind at each's end, long a share of the picture's side, the farther under the
# nearer; its twigs the share fan as long as the picture lets, none a rosette
def spray(greens, twig, n=64, leaves=11, kind="oval", long=0.38, seed=1, bears=None,
          fan=1.0):
    rng = random.Random(seed)
    d = drawn(n)
    foot = (n / 2, n - 1.5)
    ends = []
    for k in range(leaves):
        a = math.radians(-66 + 132 * (k + rng.random()) / leaves)
        size = min(long * n * rng.uniform(0.82, 1.12),
                   (n / 2 - 3) / max(abs(math.sin(a)), 0.01) - 1, n - 6)
        # as far as its leaf stays in the picture
        most = min(n - 4 - size, (n / 2 - 3) / max(abs(math.sin(a)), 0.01) - size)
        reach = most * fan * rng.choice((0.22, 0.45, 0.7, 0.95))
        ends.append((reach, a, size))
    ends.sort(reverse=True)
    for reach, a, size in ends:
        d.stroke(*foot, reach + 2, a - math.pi / 2, twig, lambda t: 0.8 / (reach + 2) + 0 * t,
                 shade=0)
    for reach, a, size in ends:
        x, y = foot[0] + reach * math.sin(a), foot[1] - reach * math.cos(a)
        d.leaf(x, y, size, a - math.pi / 2 + rng.uniform(-0.45, 0.45), rng.choice(greens),
               kind, rng.uniform(0.86, 1.12))
    borne(d, rng, bears, 4)
    return d.rows()


# a bough of needles cut out of the clear: a twig up the picture's middle and twigs off it
# either side, needles all along each, leaning on towards its end
def bough(greens, twig, n=64, long=0.14, seed=1, bears=None):
    rng = random.Random(seed)
    d = drawn(n)
    twigs = [(n / 2, n - 1.5, n - 6, 0.0)]
    for k in range(7):
        at = (n - 6) * (0.12 + 0.11 * k)
        for side in (-1, 1):
            a = side * math.radians(rng.uniform(48, 62))
            twigs.append((n / 2, n - 1.5 - at, (n / 2 - 5) * (1 - k / 10) / abs(math.sin(a)),
                          a))
    for x, y, reach, a in twigs:
        d.stroke(x, y, reach, a - math.pi / 2, twig, lambda t: 1.0 / reach + 0 * t, shade=0)
    for x, y, reach, a in twigs:
        for k in range(int(reach / 2.2)):
            t = (k + rng.random()) * 2.2
            lean = a + rng.choice((-1, 1)) * rng.uniform(0.6, 1.0)
            d.leaf(x + t * math.sin(a), y - t * math.cos(a), long * n * rng.uniform(0.8, 1.2),
                   lean - math.pi / 2, rng.choice(greens), "needle", rng.uniform(0.85, 1.15))
    borne(d, rng, bears, 3)
    return d.rows()


# a palm's leaf cut out of the clear: a rib up the picture's middle, leaflets off it either
# side, shorter towards its end
def pinnate(greens, rib, n=64, seed=1):
    rng = random.Random(seed)
    d = drawn(n)
    d.stroke(n / 2, n - 1.5, n - 4, -math.pi / 2, rib, lambda t: 1.2 / n + 0 * t, shade=0)
    for k in range(13):
        at = (n - 8) * (0.06 + 0.07 * k)
        for side in (-1, 1):
            a = side * math.radians(rng.uniform(50, 64))
            reach = (n / 2 - 3) * (1 - 0.045 * k) / abs(math.sin(a))
            d.leaf(n / 2, n - 1.5 - at, min(reach, n - 6 - at), a - math.pi / 2,
                   rng.choice(greens), "lance", rng.uniform(0.86, 1.12))
    return d.rows()


# a banana's leaf cut out of the clear: one broad blade, its rib light, its veins across it
def blade(greens, rib, n=64, seed=1):
    rng = random.Random(seed)
    d = drawn(n)
    d.stroke(n / 2, n - 1.5, n - 4, -math.pi / 2, greens[0],
             lambda t: 0.26 * np.sin(np.pi * t ** 0.7) ** 0.6, shade=0)
    for k in range(11):
        at = (n - 10) * (0.1 + 0.08 * k)
        for side in (-1, 1):
            a = side * math.radians(70)
            d.stroke(n / 2, n - 1.5 - at, n * 0.2, a - math.pi / 2,
                     rng.choice(greens[1:]), lambda t: 0.03 + 0 * t, shade=0)
    d.stroke(n / 2, n - 1.5, n - 6, -math.pi / 2, rib, lambda t: 0.9 / n + 0 * t, shade=0)
    return d.rows()


# everything made drawn in about the upright through its foot till a box wide a side holds it
# turned any way
def held(wide):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    most = max(math.hypot(v.co.x, v.co.y) for o in meshes for v in o.data.vertices)
    if 2 * most <= wide:
        return
    for o in meshes:
        for v in o.data.vertices:
            v.co.x *= wide / (2 * most)
            v.co.y *= wide / (2 * most)


def unit(v):
    long = math.sqrt(sum(c * c for c in v))
    return tuple(c / long for c in v)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


# cards painted from mat, each given by its foot's middle, the way it runs from it, the way
# out of what it grows on, how wide and how long it is and, where not the picture whole, from
# what share of the picture's height to what: turned to face that way out, lit as a face
# looking that way and a little up is, toned by tone(foot) as toned's corners
def carded(name, cards, mat, tone):
    points, faces, outs, uvs = [], [], [], []
    for foot, along, out, wide, long, *part in cards:
        low, high = part[0] if part else (0, 1)
        uvs.append(((0, low), (1, low), (1, high), (0, high)))
        across = unit(cross(out, along))
        for side, far in ((-1, 0), (1, 0), (1, 1), (-1, 1)):
            points.append(tuple(foot[k] + across[k] * side * wide / 2 + along[k] * far * long
                                for k in range(3)))
            outs.append(unit((out[0], out[1], out[2] + 0.35)))
        faces.append(tuple(range(len(points) - 4, len(points))))
    o = shaped(name, points, faces, mat, uvs)
    attr = o.data.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
    o.data.color_attributes.active_color = attr
    for poly, card in zip(o.data.polygons, cards):
        t = max(0.0, min(1.0, tone(card[0])))
        for loop in poly.loop_indices:
            attr.data[loop].color = (t, t, t, 1)
    o.data.normals_split_custom_set_from_vertices(outs)
    return o


# the cards of sprays standing out of the balls given, each (x, y, z, radius) and, of one
# flatter than round, how high half of it is: each so many round a ball from its top to under
# its waist, its foot in the ball, its end out of it, lifted off the ball's face by degrees
# between those of lift: hanging, or standing out as a rosette's leaves
def sprayed(balls, each, wide, long, seed, lift=(28, 52)):
    rng = random.Random(seed)
    cards = []
    for x, y, z, r, *flat in balls:
        for k in range(each):
            h = 1 - 1.45 * (k + rng.random()) / each
            a = rng.uniform(0, 2 * math.pi)
            s = math.sqrt(max(1 - h * h, 0))
            out = (s * math.cos(a), s * math.sin(a), h)
            down = (h * math.cos(a), h * math.sin(a), -s)
            by = math.radians(rng.uniform(*lift))
            along = unit(tuple(down[k] * math.cos(by) + out[k] * math.sin(by)
                               for k in range(3)))
            size = rng.uniform(0.85, 1.15)
            half = flat[0] if flat else r
            foot = (x + out[0] * r * 0.78 - along[0] * long * size * 0.1,
                    y + out[1] * r * 0.78 - along[1] * long * size * 0.1,
                    z + out[2] * half * 0.78 - along[2] * long * size * 0.1)
            cards.append((foot, along, out, wide * size, long * size))
    return cards


# bark in ridges running up it, furrows between them, meeting side to side
def ridged(rgb, n=64, seed=5):
    rng = random.Random(seed)
    ridge = []
    while len(ridge) < n:
        ridge += [0.5] + [rng.uniform(0.85, 1.15)] * (rng.choice([2, 3, 3, 4, 5]) - 1)
    rows = []
    for y in range(n):
        row = []
        for x in range(n):
            # a ridge breaks and shifts now and then as it climbs
            k = ridge[(x + (1 if (y // 9 + x // 7) % 3 == 0 else 0)) % n]
            k *= rng.uniform(0.92, 1.08)
            if k > 0.6 and rng.random() < 0.03:
                k *= 0.7
            row.append((*[min(int(c * k), 255) for c in rgb], 255))
        rows.append(row)
    return rows


# cloth woven of threads over and under, a rib every few
def woven(rgb, n=64, seed=11):
    rng = random.Random(seed)
    rows = []
    for y in range(n):
        row = []
        for x in range(n):
            k = (0.9 if (x + y) % 2 else 1.05) * rng.uniform(0.96, 1.04)
            if x % 4 == 0:
                k *= 0.92
            row.append((*[min(int(c * k), 255) for c in rgb], 255))
        rows.append(row)
    return rows


# timber sawn along its grain, which runs up the image, or across it
def grained(rgb, n=32, seed=13, across=False):
    rng = random.Random(seed)
    streak = [rng.uniform(0.84, 1.1) for _ in range(n)]
    rows = []
    for y in range(n):
        row = []
        for x in range(n):
            k = streak[y if across else x] * rng.uniform(0.96, 1.04)
            row.append((*[min(int(c * k), 255) for c in rgb], 255))
        rows.append(row)
    return rows


# stone in grains, a dark fleck here and there
def speckled(rgb, n=32, seed=17):
    rng = random.Random(seed)
    rows = []
    for y in range(n):
        row = []
        for x in range(n):
            k = rng.choice([0.86, 0.94, 1, 1, 1.06])
            if rng.random() < 0.04:
                k = 0.7
            row.append((*[min(int(c * k), 255) for c in rgb], 255))
        rows.append(row)
    return rows


# roof tiles in rows, each row half a tile along from the one over it, a tile's foot in shade
def tiled(rgb, n=32, rows_of=4, across=4):
    rng = random.Random(19)
    tall, wide = n // rows_of, n // across
    tone = {}
    rows = []
    for y in range(n):
        row = []
        for x in range(n):
            course = y // tall
            along = (x + (wide // 2 if course % 2 else 0)) % n
            key = (course, along // wide)
            k = tone.setdefault(key, rng.uniform(0.88, 1.08))
            if y % tall == tall - 1:
                k *= 0.6
            elif along % wide == 0:
                k *= 0.78
            row.append((*[min(int(c * k), 255) for c in rgb], 255))
        rows.append(row)
    return rows


# a head once round: skin, hair behind and at its sides, brows, eyes and a mouth on its front,
# which wrapped lays a quarter of the way along
def face(hair=(84, 58, 40), n=32):
    rows = [[(*SKIN, 255)] * n for _ in range(n)]
    front = n // 4
    for y in range(n):
        for x in range(n):
            off = min((x - front) % n, (front - x) % n)
            if off > n * 0.3 and y < n * 0.62 or off > n * 0.22 and y < n * 0.3:
                rows[y][x] = (*hair, 255)
    eye, brow, lip = (36, 30, 30, 255), (*hair, 255), (168, 96, 88, 255)
    for side in (-1, 1):
        x = front + side * (n * 3 // 32)
        rows[n * 13 // 32][x] = eye
        rows[n * 14 // 32][x] = eye
        for dx in (0, side):
            rows[n * 11 // 32][x + dx] = brow
    for dx in (-1, 0, 1):
        rows[n * 22 // 32][front + dx] = lip
    return rows


# a flame behind glass: bright at its heart, dim by the frame
def flame(n=16):
    rows = []
    for y in range(n):
        row = []
        for x in range(n):
            off = math.hypot((x + 0.5) / n - 0.5, ((y + 0.5) / n - 0.6) * 0.8) * 2
            k = max(0.28, min(1.0, 1.25 - off * 1.1))
            row.append((int(GLOW[0] * k), int(GLOW[1] * k * k), int(GLOW[2] * k * k * k), 255))
        rows.append(row)
    return rows


# planks side by side with their joints, their grain and a nail at either end of each
def planks(n=16, boards=4, rgb=None):
    rng = random.Random(7)
    rows = []
    for y in range(n):
        row = []
        for x in range(n):
            board = x * boards // n
            r, g, b = rgb or TIMBER
            k = 0.86 + 0.07 * (board % 2) + rng.uniform(-0.04, 0.04)
            if x * boards % n < boards:
                k = 0.55
            if y in (1, n - 2) and x * boards % n >= n // 2 and x * boards % n < n // 2 + boards:
                k = 0.4
            row.append((int(r * k), int(g * k), int(b * k), 255))
        rows.append(row)
    return rows


# a walker in a coat and a hat of those colours, a pack on its back if packed
# on a skeleton: it walks (Walk), looks about (Look) and waves (Wave)
def person(name, coat, felt, trousers, packed):
    clear()
    coat, skin = pictured("coat", woven(coat), blended=True), paint("skin", SKIN)
    trousers = pictured("trousers", woven(trousers, seed=12), blended=True)
    leather, felt = paint("leather", LEATHER), paint("felt", felt)
    bones = [("body", (0, 0, 0.84), (0, 0, 1.5), None),
             ("head", (0, 0, 1.52), (0, 0, 1.9), "body")]
    for x, side in ((-0.12, "L"), (0.12, "R")):
        before = set(bpy.data.objects)
        box((x, -0.04, 0.06), (0.16, 0.28, 0.12), leather)
        clad(box((x, 0, 0.48), (0.15, 0.17, 0.72), trousers), CLOTH_SPAN)
        hang("leg." + side, before)
        before = set(bpy.data.objects)
        clad(box((x * 2.55, 0, 1.2), (0.12, 0.15, 0.5), coat), CLOTH_SPAN)
        box((x * 2.55, -0.01, 0.9), (0.1, 0.12, 0.12), skin)
        hang("arm." + side, before)
        bones.append(("leg." + side, (x, 0, 0.84), (x, 0, 0), "body"))
        bones.append(("arm." + side, (x * 2.55, 0, 1.44), (x * 2.55, 0, 0.84), "body"))
    before = set(bpy.data.objects)
    box((0, 0, 0.88), (0.44, 0.24, 0.08), leather)
    clad(box((0, 0, 1.2), (0.46, 0.26, 0.58), coat), CLOTH_SPAN)
    box((0, -0.135, 1.2), (0.05, 0.02, 0.5), leather)
    clad(box((0, 0, 1.5), (0.5, 0.3, 0.06), coat), CLOTH_SPAN)
    if packed:
        box((0, 0.2, 1.22), (0.34, 0.16, 0.42), leather)
        box((0, 0.24, 1.47), (0.3, 0.12, 0.1), paint("roll", HAY))
    hang("body", before)
    before = set(bpy.data.objects)
    box((0, 0, 1.55), (0.14, 0.14, 0.08), skin)
    wrapped(ball((0, 0, 1.68), 0.14, pictured("face", face())))
    box((0, -0.14, 1.67), (0.05, 0.06, 0.06), skin)
    post(0, 0, 1.76, 1.79, 0.26, 0.26, felt, sides=12)
    post(0, 0, 1.79, 1.9, 0.15, 0.12, felt, sides=12)
    hang("head", before)
    # made 1.9 high, it stands PERSON high under its hat: all of it drawn in about its foot
    by = PERSON / 1.9
    for o in bpy.data.objects:
        o.location = [c * by for c in o.location]
        o.scale = [c * by for c in o.scale]
    bones = [(bone, [c * by for c in head], [c * by for c in tail], parent)
             for bone, head, tail, parent in bones]
    arm = rigged(name, bones)
    stride = [(0, (28, 0, 0)), (0.25, (0, 0, 0)), (0.5, (-28, 0, 0)), (0.75, (0, 0, 0)),
              (1, (28, 0, 0))]
    back = [(at, (-x, y, z)) for at, (x, y, z) in stride]
    clip(arm, "Walk", {"leg.L": stride, "leg.R": back,
                       "arm.L": [(at, (0.7 * x, y, z)) for at, (x, y, z) in back],
                       "arm.R": [(at, (0.7 * x, y, z)) for at, (x, y, z) in stride]})
    clip(arm, "Look", {"head": [(0, (0, 0, 0)), (0.6, (0, 50, 0)), (1.4, (0, 50, 0)),
                                (2.2, (0, -50, 0)), (3, (0, -50, 0)), (3.6, (0, 0, 0))]})
    clip(arm, "Wave", {"arm.R": [(0, (0, 0, 0)), (0.3, (0, 0, 150)), (0.5, (0, 0, 125)),
                                 (0.7, (0, 0, 150)), (0.9, (0, 0, 125)), (1.2, (0, 0, 0))]})
    export(name)


# the metres a side a picture of cloth is laid at: more than the longest face clad in it
CLOTH_SPAN = 0.8

# how tall a person stands under its hat, and how thick its arm is, which a railing is as
PERSON = 1.7
ARM = 0.12 * PERSON / 1.9

# how wide a bridge's deck is across: the island's road, two lanes of 3 m, and a kerb of half a
# metre either side (relief/bridge.go)
DECK = 2 * 3 + 2 * 0.5

PLAYER = (230, 80, 80)
RIVAL = (70, 110, 230)
WALL = (235, 230, 218)
CANTARIA = (86, 83, 79)
BASALT = (132, 126, 120)
ROOF = (190, 92, 60)
PIER = (160, 150, 135)


def walker():
    person("walker", PLAYER, FELT, TROUSERS, False)


def rival():
    person("rival", RIVAL, (60, 62, 74), (84, 76, 66), False)


def porter():
    person("porter", PLAYER, (150, 120, 70), (96, 84, 70), True)


def traveller():
    person("traveller", PLAYER, HAY, TROUSERS, True)


def cart():
    clear()
    boards = pictured("planks", planks())
    timber, iron = paint("timber", DARK_TIMBER), paint("iron", IRON)
    faced(box((0, 0, 0.72), (1.2, 2.2, 0.1), boards))
    for x in (-0.6, 0.6):
        faced(box((x, 0, 0.98), (0.06, 2.2, 0.42), boards))
    for y in (-1.1, 1.1):
        faced(box((0, y, 0.98), (1.26, 0.06, 0.42), boards))
    for y in (-0.7, 0.7):
        bar((0, y, 0.48), 1.6, 0.05, iron, (0, QUARTER, 0))
        for x in (-0.74, 0.74):
            bar((x, y, 0.48), 0.1, 0.48, timber, (0, QUARTER, 0), sides=14)
            bar((x * 1.09, y, 0.48), 0.06, 0.1, iron, (0, QUARTER, 0))
            for spoke in range(4):
                box((x * 1.075, y, 0.48), (0.02, 0.07, 0.9), paint("spoke", TIMBER),
                    (spoke * math.pi / 4, 0, 0))
    hay = ball((0, 0.05, 1.2), 0.6, paint("hay", HAY), squash=(0.92, 1.7, 0.62), smooth=False)
    rough(hay, 0.05, 5)
    body = joined("cart", [])
    # it stands on its wheels, and its shaft, hung on its front board, comes down on its bar
    for x in (-0.74, 0.74):
        for y in (-0.7, 0.7):
            rest("wheel", (x, y, 0), body)
    before = list(bpy.data.objects)
    for x in (-0.4, 0.4):
        box((x, -1.75, 0.66), (0.07, 1.3, 0.07), timber)
    box((0, -2.36, 0.66), (0.9, 0.07, 0.07), timber)
    shaft = hung(joined("shaft", before, at=(0, -1.1, 0.66)), body)
    rest("shaft", (0, -2.36, 0.625), shaft)
    export("cart")


# a street lamp of wrought iron, a metal that gleams, its glass glowing with its flame's picture
def lamp():
    clear()
    iron = paint("iron", IRON, rough=0.5, metal=1.0)
    glow = pictured("flame", flame(), glows=True)
    post(0, 0, 0, 0.14, 0.24, 0.19, iron, sides=8)
    post(0, 0, 0.14, 0.6, 0.11, 0.07, iron, sides=8)
    post(0, 0, 0.6, 3.14, 0.06, 0.05, iron, sides=8)
    post(0, 0, 3.14, 3.24, 0.07, 0.19, iron, sides=4)
    faced(box((0, 0, 3.45), (0.24, 0.24, 0.44), glow))
    for x, y in ((-0.13, -0.13), (0.13, -0.13), (0.13, 0.13), (-0.13, 0.13)):
        box((x, y, 3.45), (0.03, 0.03, 0.46), iron)
    post(0, 0, 3.67, 3.91, 0.27, 0.05, iron, sides=4)
    ball((0, 0, 3.95), 0.05, iron, detail=1)
    export("lamp")


# a stretch of a bridge's deck 4 m long and as wide as DECK, drawn out over whatever its game lays
# it on: planks on four beams, railed a metre high by posts 2 m apart under two rails as thick as
# an arm
def deck():
    clear()
    # boards a quarter of a metre wide across the deck
    boards = pictured("planks", planks(n=112, boards=28))
    timber = paint("timber", DARK_TIMBER)
    long = 4.0
    half = DECK / 2
    faced(box((0, 0, 0.15), (DECK, long, 0.1), boards))
    for x in (-2.7, -0.9, 0.9, 2.7):
        box((x, 0, 0.05), (0.16, long, 0.1), timber)
    for x in (-half + ARM / 2, half - ARM / 2):
        for y in (-long / 4, long / 4):
            box((x, y, 0.7), (ARM, ARM, 1.0), timber)
        for z in (0.7, 1.2 - ARM / 2):
            box((x, 0, z), (ARM, long, ARM), timber)
    export("deck")


# a bridge's pier of dressed stone, 4 high where it is not stretched: a footing, a shaft, a
# corbel and a cap across the whole deck it carries
def pier():
    clear()
    picture, bumps = masonry(rgb=PIER)
    stone = pictured("stone", picture, bumps=bumps, rough=0.9)
    clad(box((0, 0, 0.25), (0.9, 0.9, 0.5), stone), 1.2)
    clad(box((0, 0, 1.95), (0.625, 0.625, 2.9), stone), 1.2)
    clad(box((0, 0, 3.55), (DECK / 2, 0.75, 0.3), stone), 1.2)
    clad(box((0, 0, 3.85), (DECK, 0.75, 0.3), stone), 1.2)
    export("pier")


# a wall of lime over a plinth of dark basalt, a window in it arched and framed in the same
# stone, so many pixels a metre
def walled(wide, tall, px=16):
    rng = random.Random(23)
    w, h = int(wide * px), int(tall * px)
    rows = []
    for y in range(h):
        up = (h - 1 - y) / px
        row = []
        for x in range(w):
            across = (x + 0.5) / px - wide / 2
            k = rng.uniform(0.97, 1.02)
            rgb = WALL
            if up < 0.45:
                rgb, k = CANTARIA, rng.uniform(0.9, 1.08)
            arch = 2.9 + math.sqrt(max(0.4 ** 2 - across ** 2, 0))
            frame = 3.02 + math.sqrt(max(0.52 ** 2 - across ** 2, 0))
            if abs(across) < 0.52 and 1.48 < up < frame:
                rgb, k = CANTARIA, rng.uniform(0.92, 1.06)
            if abs(across) < 0.4 and 1.6 < up < arch:
                rgb, k = (46, 58, 82), 1 + 0.25 * (up - 1.6) / 1.7
                if abs(across) < 0.03 or abs(up - 2.5) < 0.03:
                    rgb, k = CANTARIA, 1
            row.append((*[min(int(c * k), 255) for c in rgb], 255))
        rows.append(row)
    return rows


# a tower's side: lime between corners of dressed basalt, a door at its foot and an opening
# for its bell under its top
def towered(wide, tall, px=16):
    rng = random.Random(29)
    w, h = int(wide * px), int(tall * px)
    rows = []
    for y in range(h):
        up = (h - 1 - y) / px
        row = []
        for x in range(w):
            across = (x + 0.5) / px - wide / 2
            k = rng.uniform(0.97, 1.02)
            rgb = WALL
            # its corner stones long and short in turn
            reach = 0.22 if int(up / 0.4) % 2 else 0.34
            if wide / 2 - abs(across) < reach or up < 0.45 or tall - up < 0.25:
                rgb, k = CANTARIA, rng.uniform(0.9, 1.08)
            door = 1.9 + math.sqrt(max(0.5 ** 2 - across ** 2, 0))
            if abs(across) < 0.62 and up < door + 0.14:
                rgb, k = CANTARIA, rng.uniform(0.92, 1.06)
            if abs(across) < 0.5 and up < door:
                rgb, k = (96, 62, 40), 0.9 + 0.12 * (int(across * 8) % 2)
            bell = tall - 1.5 + math.sqrt(max(0.36 ** 2 - across ** 2, 0))
            if abs(across) < 0.36 and tall - 2.4 < up < bell:
                rgb, k = (30, 30, 34), 1
            row.append((*[min(int(c * k), 255) for c in rgb], 255))
        rows.append(row)
    return rows


# a chapel of a nave 6 long and 4 wide under a tiled roof, its tower at its west end over the
# door, running along x
def chapel():
    clear()
    wall = pictured("wall", walled(2, 4.5))
    for x in (-2, 0, 2):
        fronted(box((x, 0, 2.25), (2, 4, 4.5), wall))
    lime = paint("lime", WALL)
    tiles = pictured("tiles", tiled(ROOF, 64, 16, 16))
    eave, ridge = 4.5, 6.1
    slopes = [(-3.15, -2.2, eave - 0.08), (3.15, -2.2, eave - 0.08), (3.15, 0, ridge),
              (-3.15, 0, ridge), (-3.15, 2.2, eave - 0.08), (3.15, 2.2, eave - 0.08)]
    clad(shaped("roof", slopes, [(0, 1, 2, 3), (3, 2, 5, 4)], tiles), 6.6)
    shaped("gables", [(-3, -2, eave), (-3, 2, eave), (-3, 0, ridge), (3, -2, eave),
                      (3, 2, eave), (3, 0, ridge)], [(0, 2, 1), (3, 4, 5)], lime)
    side = pictured("tower", towered(1.8, 8))
    fronted(box((-2.3, 0, 4), (1.8, 1.8, 8), side))
    spire = post(-2.3, 0, 8, 9.3, 1.36, 0.03, pictured("spire", tiled(BASALT, 32, 4, 4)),
                 sides=4)
    wrapped(spire, turns=4, aligned=True)
    spire.rotation_euler = (0, 0, math.pi / 4)
    iron = paint("iron", IRON, metal=1.0)
    box((-2.3, 0, 9.65), (0.07, 0.07, 0.7), iron)
    box((-2.3, 0, 9.75), (0.07, 0.4, 0.07), iron)
    export("chapel")


# the island's washes of lime, the green of its shutters, the red of Santana's boards
WHITE = (247, 246, 240)
CREAM = (246, 240, 212)
OCHRE = (239, 210, 164)
ROSE = (239, 192, 180)
YELLOW = (242, 228, 162)
SKY = (183, 207, 224)
FORT = (232, 190, 84)
SHUTTER = (40, 86, 60)
OXBLOOD = (150, 48, 42)
ROYAL = (40, 110, 178)
SASH = (236, 234, 226)
GLASS = (50, 64, 90)
LAMPLIGHT = (255, 206, 130)
THATCH = (156, 138, 108)
OLD_ROOF = (178, 100, 70)
NEW_ROOF = (210, 114, 64)
CONCRETE = (190, 188, 182)
# basalt dressed, as the sun shows it round a door or a window, the red earth a plinth is
# painted with and the lime under a roof's eaves
FRAME = (124, 120, 114)
OXIDE = (152, 76, 58)
EAVE = (242, 240, 234)

# a wall's picture, drawn in metres across from its middle and up from its foot at px pixels a
# metre, and beside it the picture of what of it is lit after dusk: lime over a plinth painted
# foot or of stone, a band of stone so wide up each corner, a band of lime under its eaves.
# Of no wash, its lime is white and clear in its alpha wherever nothing is drawn over it: the
# game marks its material and washes it a colour of each house's own
class front:
    def __init__(self, wide, tall, wash, px=32, seed=1, stone=FRAME, plinth=0.32, foot=None,
                 pilaster=0.0, cornice=0.12, coursed=False):
        self.px, self.wide, self.tall, self.frame = px, wide, tall, stone
        self.w, self.h = round(wide * px), round(tall * px)
        self.washed = wash is None
        wash = wash or (255, 255, 255)
        self.rng = random.Random(seed)
        grain = np.random.default_rng(seed).uniform(0.98, 1.012, (self.h, self.w, 1))
        # weathered darker towards the ground
        fall = np.linspace(1.0, 0.95, self.h, dtype=np.float32)[:, None, None]
        self.rgb = np.asarray(wash, np.float32) * grain * fall
        self.lit = np.zeros((self.h, self.w, 3), np.float32)
        self.alpha = np.full((self.h, self.w), 255, np.float32)
        self.bare = np.ones((self.h, self.w), bool)
        # what is open in it, each (x0, x1, z0, z1): its windows unshuttered, and its door; and
        # the frames of all its windows and doors, shut or open
        self.holes, self.entry, self.framed = [], None, []
        if coursed:
            self.stone(-wide / 2, wide / 2, 0, tall, wash, course=0.26, block=0.44)
        if plinth and foot:
            self.fill(-wide / 2, wide / 2, 0, plinth, foot)
            self.rgb[self.span(-wide / 2, wide / 2, 0, plinth)] *= grain[:round(plinth * px)]
        elif plinth:
            self.stone(-wide / 2, wide / 2, 0, plinth, stone, course=plinth, block=0.7)
        if pilaster:
            self.stone(-wide / 2, -wide / 2 + pilaster, plinth, tall, stone, course=0.5)
            self.stone(wide / 2 - pilaster, wide / 2, plinth, tall, stone, course=0.5)
        if cornice:
            self.fill(-wide / 2, wide / 2, tall - cornice, tall, EAVE)
            self.fill(-wide / 2, wide / 2, tall - cornice, tall - cornice + 1 / px, EAVE, 0.78)

    def span(self, x0, x1, z0, z1):
        left = max(round((x0 + self.wide / 2) * self.px), 0)
        right = min(round((x1 + self.wide / 2) * self.px), self.w)
        top = max(self.h - round(z1 * self.px), 0)
        foot = min(self.h - round(z0 * self.px), self.h)
        return slice(top, foot), slice(left, right)

    def fill(self, x0, x1, z0, z1, rgb, k=1.0):
        self.rgb[self.span(x0, x1, z0, z1)] = np.asarray(rgb, np.float32) * k
        self.bare[self.span(x0, x1, z0, z1)] = False

    # the pixels mask says, painted
    def daub(self, mask, rgb, k=1.0):
        self.rgb[mask] = np.asarray(rgb, np.float32) * k
        self.bare[mask] = False

    def glow(self, x0, x1, z0, z1, k=1.0):
        self.lit[self.span(x0, x1, z0, z1)] = np.asarray(LAMPLIGHT, np.float32) * k

    # nothing of the wall there: a gap between a parapet's merlons
    def gap(self, x0, x1, z0, z1):
        self.alpha[self.span(x0, x1, z0, z1)] = 0

    # stones in courses, each of a tone of its own, a joint at its foot and its left
    def stone(self, x0, x1, z0, z1, rgb=None, course=0.3, block=None):
        rgb = rgb or self.frame
        z, k = z0, 0
        while z < z1 - 1e-6:
            top = min(z + course, z1)
            x = x0 - (block or 0) * (0.5 if k % 2 else 0)
            while x < x1 - 1e-6:
                end = min(x + (block or x1 - x0), x1)
                self.fill(max(x, x0), end, z, top, rgb, self.rng.uniform(0.9, 1.06))
                if block:
                    self.fill(max(x, x0), max(x, x0) + 1 / self.px, z, top, rgb, 0.7)
                x = end
            if block:
                self.fill(x0, x1, z, z + 1 / self.px, rgb, 0.7)
            z, k = top, k + 1

    # the pixels within r of (x, z), those over z alone where half says
    def round(self, x, z, r, half=True):
        rows, cols = np.mgrid[0:self.h, 0:self.w]
        across = (cols + 0.5) / self.px - self.wide / 2 - x
        up = (self.h - rows - 0.5) / self.px - z
        return (across ** 2 + up ** 2 < r * r) & ((up >= 0) | (not half))

    # panes between a sash's bars in the opening, lit where lit says
    def panes(self, x, sill, wide, tall, bars, lit):
        self.fill(x - wide / 2, x + wide / 2, sill, sill + tall, SASH)
        b = 1 / self.px
        cols, rows = bars
        pw, ph = (wide - b * (cols + 1)) / cols, (tall - b * (rows + 1)) / rows
        burns = self.rng.uniform(0.75, 1.0)
        for i in range(cols):
            for j in range(rows):
                x0, z0 = x - wide / 2 + b + i * (pw + b), sill + b + j * (ph + b)
                # a pane mirrors the sky brighter towards its top
                self.fill(x0, x0 + pw, z0, z0 + ph, GLASS, 0.72 + 0.4 * (j + 0.5) / rows)
                if lit:
                    self.glow(x0, x0 + pw, z0, z0 + ph, burns)

    # louvres of that colour over the opening, in two leaves
    def louvred(self, x0, x1, z0, z1, rgb):
        self.fill(x0, x1, z0, z1, rgb)
        z = z0 + 2 / self.px
        while z < z1 - 2 / self.px:
            self.fill(x0 + 1 / self.px, x1 - 1 / self.px, z, z + 1 / self.px, rgb, 0.7)
            z += 3 / self.px

    # a window framed in stone, its sash of so many panes across and up; its shutters of that
    # colour shut over it, or folded back either side of it; a balcony of iron on a slab of
    # stone before it
    def window(self, x, sill, wide=0.66, tall=1.0, shutters=None, balcony=False, lit=None,
               bars=(2, 3), framed=0.07, shut=None):
        e = framed
        self.framed.append((x - wide / 2 - e, x + wide / 2 + e, sill - e, sill + tall + e))
        if e:
            self.fill(x - wide / 2 - e, x + wide / 2 + e, sill - e, sill + tall + e, self.frame,
                      self.rng.uniform(0.95, 1.05))
        shut = self.rng.random() < 0.3 if shut is None else shut
        if shutters and shut:
            self.louvred(x - wide / 2, x + wide / 2, sill, sill + tall, shutters)
            self.fill(x - 0.5 / self.px, x + 0.5 / self.px, sill, sill + tall, shutters, 0.55)
        else:
            self.panes(x, sill, wide, tall, bars,
                       self.rng.random() < 0.55 if lit is None else lit)
            self.holes.append((x - wide / 2, x + wide / 2, sill, sill + tall))
        leaf = wide * 0.44
        if shutters and not shut:
            for side in (-1, 1):
                near = x + side * (wide / 2 + e)
                self.louvred(min(near, near + side * leaf), max(near, near + side * leaf), sill,
                             sill + tall, shutters)
        if balcony:
            reach = wide / 2 + e + (leaf if shutters and not shut else 0.12)
            self.fill(x - reach, x + reach, sill - 0.12, sill - 0.02, self.frame, 0.92)
            self.fill(x - reach, x + reach, sill + 0.9, sill + 0.9 + 1 / self.px, IRON)
            at = x - reach
            while at < x + reach:
                self.fill(at, at + 1 / self.px, sill - 0.02, sill + 0.9, IRON)
                at += 4 / self.px

    # a door of boards framed in stone, a light of glass over it where light says; under a
    # round head where arched; the house's own where entered
    def door(self, x, wide=0.9, tall=2.0, rgb=SHUTTER, light=False, arched=False, lit=None,
             framed=0.08, entered=False):
        e = framed
        self.framed.append((x - wide / 2 - e, x + wide / 2 + e, 0, tall + e))
        if entered:
            # the house is entered by it: open under its light, a leaf hung in it
            self.entry = (x - wide / 2, x + wide / 2, 0, tall - (0.3 if light else 0))
        self.fill(x - wide / 2 - e, x + wide / 2 + e, 0, tall + e, self.frame,
                  self.rng.uniform(0.95, 1.05))
        if arched:
            self.daub(self.round(x, tall, wide / 2 + e), self.frame)
            self.daub(self.round(x, tall, wide / 2), rgb, 0.8)
        boards = max(round(wide / 0.16), 2)
        for i in range(boards):
            x0 = x - wide / 2 + i * wide / boards
            self.fill(x0, x0 + wide / boards, 0.03, tall, rgb, 0.9 + 0.1 * (i % 2))
            self.fill(x0, x0 + 1 / self.px, 0.03, tall, rgb, 0.72)
        if light:
            self.panes(x, tall - 0.3, wide, 0.3, (3, 1),
                       self.rng.random() < 0.55 if lit is None else lit)
        self.fill(x + wide * 0.3, x + wide * 0.3 + 2 / self.px, tall * 0.45,
                  tall * 0.45 + 2 / self.px, IRON)

    # a band of that colour so thick under the wall's two rakes, which meet at apex over its
    # middle from base at its ends
    def rake(self, base, apex, rgb, thick):
        rows, cols = np.mgrid[0:self.h, 0:self.w]
        across = np.abs((cols + 0.5) / self.px - self.wide / 2)
        up = (self.h - rows - 0.5) / self.px
        under = base + (apex - base) * (1 - across / (self.wide / 2)) - up
        self.daub((under >= 0) & (under < thick), rgb)

    def rows(self):
        out = np.empty((self.h, self.w, 4), np.float32)
        out[..., :3] = np.clip(self.rgb, 0, 255)
        out[..., 3] = np.where(self.bare, 0, 255) if self.washed else self.alpha
        return out

    def glows(self):
        out = np.full((self.h, self.w, 4), 255, np.float32)
        out[..., :3] = self.lit
        return out


# the material of a wall drawn: its picture, what of it is lit after dusk, cut where it has
# gaps; one to be washed keeps its alpha too, which says where
def limed(name, f):
    return pictured(name, f.rows(), cut=f.washed or bool((f.alpha == 0).any()), rough=0.9,
                    lit=f.glows() if f.lit.any() else None)


# a wall standing on the ground from a to b, its outside on the right going from a to b, up to
# high and, a gable, on to top over its middle; painted with its picture whole
def wall(name, a, b, high, mat, top=None):
    whole = top or high
    points = [(a[0], a[1], 0), (b[0], b[1], 0), (b[0], b[1], high)]
    uvs = [(0, 0), (1, 0), (1, high / whole)]
    if top:
        points.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, top))
        uvs.append((0.5, 1))
    points.append((a[0], a[1], high))
    uvs.append((0, high / whole))
    return shaped(name, points, [tuple(range(len(points)))], mat, uvs=[uvs])


# how far under a storey's floor the ceiling of the one below lies, how far over its foot a
# house's ground floor, and how high a storey is from floor to floor, metres
SLAB = 0.12
FLOOR = 0.03
STOREY = 2.9


# the rectangles a wall so long and tall is left as about its holes, each (u0, u1, z0, z1), cut
# level at cuts too: as few as cover it
def pierced(long, tall, holes, cuts=()):
    us = sorted({0, long, *(h[0] for h in holes), *(h[1] for h in holes)})
    zs = sorted({0, tall, *cuts, *(h[2] for h in holes), *(h[3] for h in holes)})
    zs = [z for z in zs if 0 <= z <= tall]
    rows = []
    for z0, z1 in zip(zs, zs[1:]):
        runs, start = [], None
        for u0, u1 in zip(us, us[1:]):
            u, z = (u0 + u1) / 2, (z0 + z1) / 2
            if any(h[0] < u < h[1] and h[2] < z < h[3] for h in holes):
                if start is not None:
                    runs.append((start, u0))
                start = None
            elif start is None:
                start = u0
        if start is not None:
            runs.append((start, long))
        rows.append((z0, z1, runs))
    out = []
    for i, (z0, z1, runs) in enumerate(rows):
        for run in runs:
            # one with the row under it where that is cut the same and nothing cuts between
            if i and run in rows[i - 1][2] and z0 not in cuts:
                k = next(k for k, r in enumerate(out) if r[:2] == run and r[3] == z0)
                out[k] = (*run, out[k][2], z1)
            else:
                out.append((*run, z0, z1))
    return out


# a mesh of that name of four-cornered faces, each painted from uvs where given
def quads(name, faces, mat, uvs=None):
    if not faces:
        return None
    points = [p for f in faces for p in f]
    return shaped(name, points, [tuple(range(4 * k, 4 * k + 4)) for k in range(len(faces))], mat,
                  uvs=uvs)


# a cube empty a unit either side of at, half as large each way: a box of the model's plan
def cube(name, at, half):
    bpy.ops.object.empty_add(type="CUBE", location=at)
    o = bpy.context.active_object
    o.name = name
    o.scale = half
    return o


# how wide a flight is within a house and in a stair hall, how high a riser at the most and how
# deep a tread, and how much floor a flight keeps clear before its foot and past its head, metres
FLIGHT = 1.0
HALL_FLIGHT = 1.2
RISER = 0.19
TREAD = 0.27
LAND = 0.6
# how thick a partition is and how wide and tall a door or a doorway, metres
PARTITION = 0.12
DOOR = 0.9
DOOR_HIGH = 2.1
# how high a handrail stands over the nosings and how far apart its posts are, metres
RAIL = 0.95
POSTS = 0.9


# the face turned to look along out
def facing(face, out):
    n = [0.0, 0.0, 0.0]
    for i, p in enumerate(face):
        q = face[(i + 1) % len(face)]
        n[0] += (p[1] - q[1]) * (p[2] + q[2])
        n[1] += (p[2] - q[2]) * (p[0] + q[0])
        n[2] += (p[0] - q[0]) * (p[1] + q[1])
    return face if n[0] * out[0] + n[1] * out[1] + n[2] * out[2] > 0 else face[::-1]


# the spans of u0 to u1 left about the gaps, each (g0, g1)
def apart(u0, u1, gaps):
    out = []
    for g0, g1 in sorted(gaps):
        if g1 <= u0 or g0 >= u1:
            continue
        if g0 > u0:
            out.append((u0, g0))
        u0 = g1
    if u0 < u1:
        out.append((u0, u1))
    return out


# a mesh of that name of faces of any number of corners
def polygons(name, faces, mat):
    points, idx = [], []
    for f in faces:
        idx.append(tuple(range(len(points), len(points) + len(f))))
        points += f
    return shaped(name, points, idx, mat)


# how far the place at lies off the box of the cube o
def away(o, at):
    return sum(max(abs(at[k] - o.location[k]) - o.scale[k], 0) ** 2 for k in range(3))


# faces of that name and paint, each (at, face) of the room whose cube lies nearest the place at,
# an object a room hung on its cube: lit as of that room wherever it lies (model.Mesh.Plan)
def tied(name, items, mat, rooms):
    by = {}
    for at, face in items:
        room = min(rooms, key=lambda r: away(r, at))
        by.setdefault(room.name, (room, []))[1].append(face)
    for room, faces in by.values():
        hung(polygons(name, faces, mat), room)


# what a house's walls are made of beside their outsides, gathered wall by wall: their inner
# faces, the reveals of their openings, the panes in them and the bars across the panes; each
# face within the house with the place just within it, for the room it lies by. Its walls are
# thick thick
class shell:
    def __init__(self, thick):
        self.thick = thick
        self.inner, self.reveals, self.within, self.glass, self.bars = [], [], [], [], []
        self.inbars = []

    # a wall from a to b as wall has it, open where its picture f is, closed at its foot but under
    # its door, its picture laid from span[0] to span[1] across its image; its inner face cut at
    # the heights cuts, left out between each pair of gaps and where a partition meets it, each
    # (u0, u1) along it
    def wall(self, name, a, b, high, mat, f, top=None, cuts=(), gaps=(), meets=(), span=(0, 1)):
        th = self.thick
        whole = top or high
        long = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / long, (b[1] - a[1]) / long
        nx, ny = uy, -ux
        holes = [(x0 + long / 2, x1 + long / 2, z0, z1)
                 for x0, x1, z0, z1 in f.holes + ([f.entry] if f.entry else [])
                 if z1 <= high]

        def at(u, z, depth=0.0):
            return (a[0] + ux * u - nx * depth, a[1] + uy * u - ny * depth, z)

        def uv(u, z):
            return (span[0] + (span[1] - span[0]) * u / long, z / whole)

        outer, uvs = [], []
        for u0, u1, z0, z1 in pierced(long, high, holes):
            outer.append([at(u0, z0), at(u1, z0), at(u1, z1), at(u0, z1)])
            uvs.append([uv(u, z) for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))])
        # its foot, facing down, to the next wall's at the corner, painted as its plinth
        doors = [(h[0], h[1]) for h in holes if h[2] <= 0]
        for u0, u1 in apart(0, long - th, doors):
            outer.append([at(u0, 0), at(u0, 0, th), at(u1, 0, th), at(u1, 0)])
            uvs.append([uv(u0, 0), uv(u0, 0), uv(u1, 0), uv(u1, 0)])
        quads(name, outer, mat, uvs=uvs)
        if top:
            shaped(name + ".gable", [at(0, high), at(long, high), at(long / 2, top)], [(0, 1, 2)],
                   mat, uvs=[[uv(0, high), uv(long, high), uv(long / 2, top)]])
        for u0, u1, z0, z1 in pierced(long, high, holes, cuts):
            if any(g0 <= z0 and z1 <= g1 for g0, g1 in gaps):
                continue
            for v0, v1 in apart(max(u0, th), min(u1, long - th), meets):
                self.inner.append((at((v0 + v1) / 2, (z0 + z1) / 2, th + 0.05),
                                   [at(v1, z0, th), at(v0, z0, th), at(v0, z1, th),
                                    at(v1, z1, th)]))
        for u0, u1, z0, z1 in holes:
            # its reveals in halves, the inner of the room it opens into
            inside = at((u0 + u1) / 2, (z0 + z1) / 2, th + 0.05)
            for d0, d1, half in ((0, th / 2, None), (th / 2, th, inside)):
                faces = [
                    [at(u1, z1, d0), at(u0, z1, d0), at(u0, z1, d1), at(u1, z1, d1)],
                    [at(u0, z1, d0), at(u0, z0, d0), at(u0, z0, d1), at(u0, z1, d1)],
                    [at(u1, z0, d0), at(u1, z1, d0), at(u1, z1, d1), at(u1, z0, d1)],
                ]
                if z0 > 0:
                    faces.append([at(u0, z0, d0), at(u1, z0, d0), at(u1, z0, d1),
                                  at(u0, z0, d1)])
                if half:
                    self.within += [(half, face) for face in faces]
                else:
                    self.reveals += faces
            if z0 <= 0:
                continue
            d = th / 2
            self.glass.append([at(u0, z0, d), at(u1, z0, d), at(u1, z1, d), at(u0, z1, d)])
            # a bar down its middle and one across it, either side of the pane
            m, n, w = (u0 + u1) / 2, (z0 + z1) / 2, 0.025
            for e in (d - 0.02, d + 0.02):
                bars = [
                    [at(m - w, z0, e), at(m + w, z0, e), at(m + w, z1, e), at(m - w, z1, e)],
                    [at(u0, n - w, e), at(u1, n - w, e), at(u1, n + w, e), at(u0, n + w, e)],
                ]
                if e > d:
                    self.inbars += [(inside, face) for face in bars]
                else:
                    self.bars += bars

    def done(self, stone, rooms):
        plaster = paint("plaster", (236, 230, 216), rough=0.95)
        reveal = paint("reveal", stone, rough=0.9)
        sash = paint("sash", SASH, rough=0.6)
        tied("inside", self.inner, plaster, rooms)
        quads("reveals", self.reveals, reveal)
        tied("reveals", self.within, reveal, rooms)
        quads("bars", self.bars, sash)
        tied("bars", self.inbars, sash, rooms)
        # open where the house stands whole, drawn where it is seen plainly (Mesh.Glazed)
        quads("panes", self.glass, paint("glass", GLASS, rough=0.2))
        return plaster


def overlaps(a, b):
    return a[0] < b[2] - 1e-6 and b[0] < a[2] - 1e-6 and a[1] < b[3] - 1e-6 and b[1] < a[3] - 1e-6


def within(a, b):
    return (a[0] >= b[0] - 1e-6 and a[1] >= b[1] - 1e-6 and a[2] <= b[2] + 1e-6 and
            a[3] <= b[3] + 1e-6)


# the box round the stretch from a to b along x or y, h either side of it
def strip(a, b, h):
    if abs(b[0] - a[0]) >= abs(b[1] - a[1]):
        return (min(a[0], b[0]), a[1] - h, max(a[0], b[0]), a[1] + h)
    return (a[0] - h, min(a[1], b[1]), a[0] + h, max(a[1], b[1]))


def way(a, b):
    l = math.hypot(b[0] - a[0], b[1] - a[1])
    return ((b[0] - a[0]) / l, (b[1] - a[1]) / l)


# a flight's line from its foot through where it turns to its head, wide wide, along x and y:
# the boxes of its legs, each reaching past a turn by half its width (its band, and the hole it
# leaves in the floor it climbs to)
class Run:
    def __init__(self, points, wide):
        self.points, self.wide = points, wide
        h = wide / 2
        self.legs = []
        for j, (p, q) in enumerate(zip(points, points[1:])):
            u = way(p, q)
            back = h if j > 0 else 0
            on = h if j < len(points) - 2 else 0
            self.legs.append(strip((p[0] - u[0] * back, p[1] - u[1] * back),
                                   (q[0] + u[0] * on, q[1] + u[1] * on), h))


# the boxes, two lying side by side as long, less than a tenth apart, as one and one within
# another left out
def merged(boxes):
    boxes = list(boxes)
    again = True
    while again:
        again = False
        for i, a in enumerate(boxes):
            for j, b in enumerate(boxes):
                if i == j:
                    continue
                if within(b, a):
                    del boxes[j]
                    again = True
                    break
                for k in (0, 1):
                    m = 1 - k
                    if (abs(a[k] - b[k]) < 1e-3 and abs(a[k + 2] - b[k + 2]) < 1e-3 and
                            b[m] - a[m + 2] < 0.1 and a[m] - b[m + 2] < 0.1):
                        boxes[i] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]),
                                    max(a[3], b[3]))
                        del boxes[j]
                        again = True
                        break
                if again:
                    break
            if again:
                break
    return boxes


# a flight's line from its foot through where it turns to its head, wide wide: where along it a
# place lies and the band it covers between two places along it, its turns' squares swept by
# winders round their inner corners
class Line:
    def __init__(self, points, wide):
        self.p, self.half = points, wide / 2
        self.u, self.start = [], [0.0]
        for a, b in zip(points, points[1:]):
            self.u.append(way(a, b))
            self.start.append(self.start[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        self.length = self.start[-1]

    def at(self, leg, s):
        a, u = self.p[leg], self.u[leg]
        return (a[0] + u[0] * (s - self.start[leg]), a[1] + u[1] * (s - self.start[leg]))

    # the zones along it: ("leg", j, from, to) and ("turn", k, from, to)
    def zones(self):
        h, out = self.half, []
        legs = len(self.u)
        for j in range(legs):
            lo = self.start[j] + (h if j > 0 else 0)
            hi = self.start[j + 1] - (h if j < legs - 1 else 0)
            out.append(("leg", j, lo, hi))
            if j < legs - 1:
                k = j + 1
                out.append(("turn", k, self.start[k] - h, self.start[k] + h))
        return out

    # the polygons covering the band from s0 to s1 along it
    def band(self, s0, s1):
        h, polys = self.half, []
        for kind, j, lo, hi in self.zones():
            a, b = max(s0, lo), min(s1, hi)
            if b - a <= 1e-6:
                continue
            if kind == "leg":
                n = (-self.u[j][1], self.u[j][0])
                pa, pb = self.at(j, a), self.at(j, b)
                polys.append([(pa[0] - n[0] * h, pa[1] - n[1] * h),
                              (pb[0] - n[0] * h, pb[1] - n[1] * h),
                              (pb[0] + n[0] * h, pb[1] + n[1] * h),
                              (pa[0] + n[0] * h, pa[1] + n[1] * h)])
                continue
            i, o = self.u[j - 1], self.u[j]
            c = self.p[j]
            inner = (c[0] - i[0] * h + o[0] * h, c[1] - i[1] * h + o[1] * h)

            def hit(t):
                cs, sn = math.cos(t), math.sin(t)
                d = (-o[0] * cs + i[0] * sn, -o[1] * cs + i[1] * sn)
                r = min(2 * h / max(cs, 1e-9), 2 * h / max(sn, 1e-9))
                return (inner[0] + d[0] * r, inner[1] + d[1] * r)

            ta = (a - lo) / (2 * h) * math.pi / 2
            tb = (b - lo) / (2 * h) * math.pi / 2
            poly = [inner, hit(ta)]
            if ta < math.pi / 4 < tb:
                poly.append(hit(math.pi / 4))
            poly.append(hit(tb))
            polys.append(poly)
        return polys

    # the place on a side of the leg j a share of half its width off its line, at s along it;
    # side 1 its left
    def beside(self, j, s, side, share=1.0):
        n = (-self.u[j][1], self.u[j][0])
        p = self.at(j, s)
        off = self.half * side * share
        return (p[0] + n[0] * off, p[1] + n[1] * off)


# the polygon p of (x, y) wound counter-clockwise seen from above
def ccw(p):
    n = len(p)
    area = sum(p[i][0] * p[(i + 1) % n][1] - p[(i + 1) % n][0] * p[i][1] for i in range(n))
    return p if area > 0 else p[::-1]


# a bar th wide and deep from (a, za) to (b, zb), its middle on that line, without its ends
def railed(a, za, b, zb, th, deep):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l = math.hypot(dx, dy)
    nx, ny = -dy / l * th / 2, dx / l * th / 2
    ring = [(-1, -1), (1, -1), (1, 1), (-1, 1)]

    def corner(p, z, k):
        sx, sz = ring[k]
        return (p[0] + sx * nx, p[1] + sx * ny, z + sz * deep / 2)

    return [[corner(a, za, k), corner(b, zb, k), corner(b, zb, (k + 1) % 4),
             corner(a, za, (k + 1) % 4)] for k in range(4)]


# the sides of a post th square at p from z0 up to z1
def upright(p, z0, z1, th):
    x, y, h = p[0], p[1], th / 2
    ring = ccw([(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h)])
    return [[(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)]
            for a, b in zip(ring, ring[1:] + ring[:1])]


def on_side(e, room):
    a, b = e
    for k, edge in ((0, room[0]), (0, room[2]), (1, room[1]), (1, room[3])):
        if abs(a[k] - edge) < 1e-4 and abs(b[k] - edge) < 1e-4:
            return True
    return False


# how deep under its nosing a step of a flight over another is: its soffit's steps
SOFFIT = 0.16


# the sides of the prism over the polygon poly from z0 up to z1, each facing out of it, those
# along the room's walls left out; its top and, where bottom says, its bottom
def prism_of(poly, z0, z1, room, bottom=True):
    poly = ccw(poly)
    faces = [[(x, y, z1) for x, y in poly]]
    if bottom:
        faces.append([(x, y, z0) for x, y in poly[::-1]])
    for a, b in zip(poly, poly[1:] + poly[:1]):
        if on_side((a, b), room):
            continue
        faces.append([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)])
    return faces


# a flight of n risers along points from z0 to z1 in its room: its treads, each its riser's
# height over the last, solid from z0 where solid says, else a step deep under its nosing, their
# faces against the room's walls and under the next tread left out; and its rails: a handrail
# RAIL over the nosings along each side of a leg the room's walls leave free, on posts POSTS
# apart, as thick as an arm
def flight(points, wide, n, z0, z1, room, solid=True):
    line = Line(points, wide)
    t, r = line.length / n, (z1 - z0) / n
    polys = []
    for k in range(1, n + 1):
        for poly in line.band(k * t - t / 2, min(k * t + t / 2, line.length)):
            polys.append((k, ccw(poly)))
    key = lambda p: (round(p[0], 4), round(p[1], 4))
    owners = {}
    for i, (k, poly) in enumerate(polys):
        for a, b in zip(poly, poly[1:] + poly[:1]):
            owners.setdefault(frozenset((key(a), key(b))), []).append((k, i))
    treads, risers = [], []
    for i, (k, poly) in enumerate(polys):
        top = z0 + k * r
        if not solid:
            faces = prism_of(poly, top - r - SOFFIT, top, room)
            treads.append(faces[0])
            risers += faces[1:]
            continue
        treads.append([(x, y, top) for x, y in poly])
        for a, b in zip(poly, poly[1:] + poly[:1]):
            shared = owners[frozenset((key(a), key(b)))]
            if any(o != i and (ok == k or ok > k) for ok, o in shared) or on_side((a, b), room):
                continue
            risers.append([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], top),
                           (a[0], a[1], top)])
    up = lambda s: z0 + (z1 - z0) * s / line.length
    rails = []
    for kind, j, lo, hi in line.zones():
        if kind != "leg" or hi - lo < 0.2:
            continue
        for side in (1, -1):
            edge = (line.beside(j, lo, side), line.beside(j, hi, side))
            if on_side(edge, room):
                continue
            inset = 1 - ARM / line.half
            a, b = line.beside(j, lo + 1e-4, side, inset), line.beside(j, hi - 1e-4, side, inset)
            rails += railed(a, up(lo) + RAIL, b, up(hi) + RAIL, ARM, ARM * 0.7)
            m = max(1, round((hi - lo) / POSTS))
            for q in range(m + 1):
                s = lo + (hi - lo) * q / m
                p = line.beside(j, min(max(s, lo + 1e-4), hi - 1e-4), side, inset)
                floor = z0 + max(math.floor(s / t + 0.5), 0) * r
                rails += upright(p, floor, up(s) + RAIL, ARM * (0.6 if 0 < q < m else 1.0))
    return treads, risers, rails


# a balustrade RAIL over a floor at z along the stretch from a to b, as thick as an arm
def balustrade(a, b, z):
    faces = railed(a, z + RAIL, b, z + RAIL, ARM, ARM * 0.7)
    m = max(1, round(math.hypot(b[0] - a[0], b[1] - a[1]) / POSTS))
    for q in range(m + 1):
        p = (a[0] + (b[0] - a[0]) * q / m, a[1] + (b[1] - a[1]) * q / m)
        faces += upright(p, z, z + RAIL, ARM * (0.6 if 0 < q < m else 1.0))
    return faces


# the rectangles of the box room left about the holes, each a box
def holed(room, holes):
    x0, y0, x1, y1 = room
    xs = sorted({x0, x1, *(min(max(c, x0), x1) for h in holes for c in (h[0], h[2]))})
    ys = sorted({y0, y1, *(min(max(c, y0), y1) for h in holes for c in (h[1], h[3]))})
    out = []
    for a, b in zip(xs, xs[1:]):
        for c, d in zip(ys, ys[1:]):
            x, y = (a + b) / 2, (c + d) / 2
            if not any(h[0] < x < h[2] and h[1] < y < h[3] for h in holes):
                out.append((a, c, b, d))
    return out


def flat(box, z, up=True):
    x0, y0, x1, y1 = box
    face = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    return face if up else face[::-1]


# the stretches of the holes' edges over no other hole within the room and along its walls, each
# (a, b, the way into the hole), those running on into one another as one
def edges(room, holes):
    cuts = sorted({c for h in holes for c in h})
    inside = lambda x, y, boxes: any(b[0] < x < b[2] and b[1] < y < b[3] for b in boxes)
    free, walled = [], []
    for h in holes:
        for (ax, ay), (bx, by) in (((h[0], h[1]), (h[2], h[1])), ((h[2], h[1]), (h[2], h[3])),
                                   ((h[2], h[3]), (h[0], h[3])), ((h[0], h[3]), (h[0], h[1]))):
            dx, dy = bx - ax, by - ay
            l = abs(dx) + abs(dy)
            ts = sorted({0.0, 1.0, *((c - ax) / dx for c in cuts if dx and 0 < (c - ax) / dx < 1),
                         *((c - ay) / dy for c in cuts if dy and 0 < (c - ay) / dy < 1)})
            for t0, t1 in zip(ts, ts[1:]):
                p = (ax + dx * t0, ay + dy * t0)
                q = (ax + dx * t1, ay + dy * t1)
                # the ring runs counter-clockwise: its right is out of the hole
                out = (dy / l, -dx / l)
                m = ((p[0] + q[0]) / 2 + out[0] * 1e-3, (p[1] + q[1]) / 2 + out[1] * 1e-3)
                if inside(*m, holes):
                    continue
                (free if inside(*m, [room]) else walled).append((p, q, (-out[0], -out[1])))
    return joined_up(free), joined_up(walled)


def joined_up(stretches):
    out = list(stretches)
    again = True
    while again:
        again = False
        for i, (p, q, d) in enumerate(out):
            for j, (p2, q2, d2) in enumerate(out):
                if i != j and d == d2 and math.hypot(q[0] - p2[0], q[1] - p2[1]) < 1e-6:
                    out[i] = (p, q2, d)
                    del out[j]
                    again = True
                    break
            if again:
                break
    return out


# the stretches of the free edges of a hole a balustrade stands along: all but where a flight
# is come off at its head or gone onto at its foot, each open (place, way along the flight,
# width) cutting its width out of the edge across it there; none shorter than a post's gap
def guarded(free, opened):
    out = []
    for p, q, _ in free:
        k = 0 if abs(q[0] - p[0]) > abs(q[1] - p[1]) else 1
        lo, hi = min(p[k], q[k]), max(p[k], q[k])
        cuts = []
        for at, u, wide in opened:
            # an edge across the flight's way, through its end
            if abs(u[k]) > 0.5 or abs(at[1 - k] - p[1 - k]) > 1e-3:
                continue
            cuts.append((at[k] - wide / 2, at[k] + wide / 2))
        for u0, u1 in apart(lo, hi, cuts):
            if u1 - u0 < 0.25:
                continue
            a, b = list(p), list(p)
            a[k], b[k] = u0, u1
            out.append((tuple(a), tuple(b)))
    return out


# the metres a side a roof's tiles are laid at, as fine on every roof: a picture this many
# pixels a side for this many metres
TILE_PX = 64
TILE_SPAN = 6.6


# tiles of that colour clad over at least span metres of a roof
def tiles(rgb, span=TILE_SPAN):
    k = max(1, math.ceil(span / TILE_SPAN))
    return pictured("tiles", tiled(rgb, TILE_PX * k, 16 * k, 16 * k), rough=0.8), TILE_SPAN * k


# a roof over walls 2a long and 2b wide about at, their tops at eave: its slopes rise by rise
# to a ridge along x, or along y where across says, and hang over the walls by over, hipped at
# its ends or gabled; of tiles of the colour rgb
def roofed(name, a, b, eave, rise, rgb, gabled=False, over=0.22, at=(0, 0), across=False):
    if across:
        a, b = b, a
    low, top = eave - over * rise / b, eave + rise
    far, side = a + over, b + over
    if gabled:
        points = [(-far, -side, low), (far, -side, low), (far, 0, top), (-far, 0, top),
                  (-far, side, low), (far, side, low)]
        faces = [(0, 1, 2, 3), (5, 4, 3, 2)]
    elif a - b < 0.05:
        points = [(-far, -side, low), (far, -side, low), (far, side, low), (-far, side, low),
                  (0, 0, top)]
        faces = [(0, 1, 4), (2, 3, 4), (1, 2, 4), (3, 0, 4)]
    else:
        points = [(-far, -side, low), (far, -side, low), (far, side, low), (-far, side, low),
                  (b - a, 0, top), (a - b, 0, top)]
        faces = [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)]
    if across:
        # turned to run along y: mirrored over the diagonal, its faces wound back
        points = [(y, x, z) for x, y, z in points]
        faces = [f[::-1] for f in faces]
    mat, span = tiles(rgb, 2 * max(far, math.hypot(side, top - low)) + 0.2)
    o = shaped(name, [(x + at[0], y + at[1], z) for x, y, z in points], faces, mat)
    return clad(o, span)


# a chimney of lime under a cap of its own, as the island's kitchens have
def chimney(x, y, low, high, wash, cap):
    box((x, y, (low + high) / 2), (0.4, 0.4, high - low), paint("chimney", wash, rough=0.9))
    post(x, y, high, high + 0.25, 0.38, 0.05, paint("cap", cap, rough=0.8), sides=4)
    bpy.context.active_object.rotation_euler = (0, 0, math.pi / 4)


# the sides of the box room the box other lies across a partition from: the axis it lies
# across, the edges of the two either side of the partition and how far they run beside each
# other along the other axis; None of two not beside each other
def meeting(a, b):
    for k in (0, 1):
        j = 1 - k
        lo, hi = max(a[j], b[j]), min(a[j + 2], b[j + 2])
        if hi - lo < 1e-6:
            continue
        if 0 < b[k] - a[k + 2] < 0.3:
            return k, a[k + 2], b[k], lo, hi
        if 0 < a[k] - b[k + 2] < 0.3:
            return k, b[k + 2], a[k], lo, hi
    return None


# how a house's inside is laid out, the same on every storey as its bearing walls are: its rooms,
# each a box of the frame within its walls (x along its front, -y its front), A and B either side
# of its middle, and the name of its room a storey; the doorways between two rooms beside each
# other, each where along the partition between them and on which storeys; the door in from the
# street, into which room where along the front; and its flights of stairs, each in a room from a
# storey to the next, its line from its foot through where it turns to its head, turning on a
# landing where it says
class Layout:
    def __init__(self, A, B, floors, storey):
        self.A, self.B, self.floors, self.storey = A, B, floors, storey
        self.rooms, self.doors, self.flights, self.entry = {}, [], [], None

    def room(self, key, box, *names, small=False):
        names = names or (key,)
        self.rooms[key] = (box, [names[min(s, len(names) - 1)] for s in range(self.floors)],
                           small)

    def door(self, a, b, at, storeys=None):
        for s in storeys if storeys is not None else range(self.floors):
            self.doors.append((s, a, b, at))

    def enter(self, key, x):
        self.entry = (key, x)

    def flight(self, s, key, points, landings=None, wide=FLIGHT):
        self.flights.append((s, key, points, landings or [False] * len(points), wide))

    # the floor of a storey and the ceiling over it, under the roof's eaves top
    def levels(self, s, top):
        z = s * self.storey if s else FLOOR
        over = (s + 1) * self.storey - SLAB if s + 1 < self.floors else top - 0.02
        return z, over

    # a straight flight in the room key from the storey s, along the axis (0 x, 1 y) the way sense,
    # its line across it at across and its foot at foot along it
    def straight(self, s, key, axis, sense, across, foot, wide=FLIGHT):
        rise = self.storey - (FLOOR if s == 0 else 0)
        long = math.ceil(rise / RISER - 1e-9) * TREAD
        at = lambda along: (along, across) if axis == 0 else (across, along)
        self.flight(s, key, [at(foot), at(foot + sense * long)], wide=wide)

    # a flight of two legs over a landing in the room key from the storey s up to the next: up
    # along the axis the way sense at across0 to a landing against land, along it and back at
    # across1; the legs as long as their risers' treads and half a width onto the landing
    def dogleg(self, s, key, axis, sense, across0, across1, land, wide=HALL_FLIGHT):
        rise = self.storey - (FLOOR if s == 0 else 0)
        long = math.ceil(rise / 2 / RISER - 1e-9) * TREAD + wide / 2
        turn = land - sense * wide / 2
        at = lambda along, across: (along, across) if axis == 0 else (across, along)
        self.flight(s, key, [at(turn - sense * long, across0), at(turn, across0),
                             at(turn, across1), at(turn - sense * long, across1)],
                    landings=[False, True, True, False], wide=wide)

    # the box of the room key
    def box(self, key):
        return self.rooms[key][0]

    # what is wrong with it: rooms overlapping or leaving the frame not filled but by partitions,
    # a doorway off the partition between its rooms, a flight out of its room
    def check(self, name):
        A, B = self.A, self.B
        boxes = [r[0] for r in self.rooms.values()]
        step = 0.05
        for i in range(int(2 * A / step)):
            for j in range(int(2 * B / step)):
                x, y = -A + (i + 0.5) * step, -B + (j + 0.5) * step
                inside = [b for b in boxes if b[0] < x < b[2] and b[1] < y < b[3]]
                if len(inside) > 1:
                    raise ValueError("%s: rooms overlap at (%.2f, %.2f)" % (name, x, y))
                if not inside:
                    near = [b for b in boxes if max(b[0] - x, x - b[2], b[1] - y, y - b[3])
                            < PARTITION + 1e-3]
                    if len(near) < 2:
                        raise ValueError("%s: nothing at (%.2f, %.2f)" % (name, x, y))
        for b in boxes:
            if b[0] < -A - 1e-6 or b[1] < -B - 1e-6 or b[2] > A + 1e-6 or b[3] > B + 1e-6:
                raise ValueError("%s: a room past the walls %s" % (name, b))
        for s, a, b, at in self.doors:
            m = meeting(self.box(a), self.box(b))
            if m is None or not m[3] + DOOR / 2 <= at <= m[4] - DOOR / 2:
                raise ValueError("%s: the doorway %s-%s at %.2f off their partition %s" %
                                 (name, a, b, at, m))
        for s, key, points, landings, wide in self.flights:
            room = self.box(key)
            for leg in Run(points, wide).legs:
                if not within(leg, room):
                    raise ValueError("%s: a flight past its room %s: %s" % (name, key, leg))
        key, x = self.entry
        box = self.box(key)
        if box[1] > -B + 1e-6 or not box[0] + DOOR / 2 <= x <= box[2] - DOOR / 2:
            raise ValueError("%s: the door in off its room %s" % (name, key))

    # the holes in the floor of the storey s of the room key: the legs of the flights climbing
    # to it, those side by side as one
    def holes(self, s, key):
        out = []
        for fs, fk, points, _, wide in self.flights:
            if fs == s - 1 and fk == key:
                out += Run(points, wide).legs
        return merged(out)

    # the boxes of the flights in the room key on the storey s, those climbing from it and those
    # climbing to it
    def stairs(self, s, key):
        out = []
        for fs, fk, points, _, wide in self.flights:
            if fk == key and fs in (s, s - 1):
                out += Run(points, wide).legs
        return out


# the windows of a house's wall a storey: in each room on it the most a stretch so long takes,
# evenly along it and none over a flight against the wall nor by its door; each its place along
# the wall's picture, how wide its room's stretch is, and the room's
def bays(plan, wall, s, door=None):
    A, B = plan.A, plan.B
    out = []
    for key, (box, names, small) in plan.rooms.items():
        x0, y0, x1, y1 = box
        stretch = {
            "front": (y0 <= -B + 1e-6, x0, x1, lambda u: u),
            "back": (y1 >= B - 1e-6, -x1, -x0, lambda u: -u),
            "right": (x1 >= A - 1e-6, y0, y1, lambda u: u),
            "left": (x0 <= -A + 1e-6, -y1, -y0, lambda u: -u),
        }[wall]
        on, p0, p1, house = stretch
        if not on:
            continue
        # the house's coordinate along the wall a place in its picture lies at
        along = 0 if wall in ("front", "back") else 1
        over = [(min(b[along], b[along + 2]), max(b[along], b[along + 2]))
                for b in plan.stairs(s, key)
                if (b[1] <= -B + 0.05 if wall == "front" else b[3] >= B - 0.05
                    if wall == "back" else b[2] >= A - 0.05 if wall == "right"
                    else b[0] <= -A + 0.05)]
        spans = [(p0, p1)]
        if door is not None and door[0] == key:
            spans = apart(p0, p1, [(door[1] - door[2] - 0.5, door[1] + door[2] + 0.5)])
        for q0, q1 in spans:
            long = q1 - q0
            if long < (0.9 if small else 1.3):
                continue
            n = 1 if small else max(1, int((long + 0.4) / 2.4))
            for i in range(n):
                x = q0 + (i + 0.5) * long / n
                if any(lo - 0.6 < house(x) < hi + 0.6 for lo, hi in over):
                    continue
                out.append((x, key, small))
    return out


# a house so long and wide of so many storeys, its front towards -y, its walls thick thick and
# open at its windows and its door, laid out within as layout lays a Layout, a lamp a room: lime
# of that wash, or white for the game to wash (its materials front, back, side, chimney and
# tower), over a plinth painted foot, stone round its openings and, so wide, up its corners;
# shutters and a door of those colours, balconies before its upper windows on the street if
# balconies says, doors under round heads along its shop's front where shop says, a great door
# and small high windows where barn says; under a roof hipped, gabled or flat of tiles of that
# colour, its ridge along x or, across, along y. Plain says a house of today: wide panes in thin
# frames. A chimney over the room smokes names; more(a, b, tall, rise) adds what is its own
def house(name, long, wide, floors, layout, wash=None, kind="hip", across=False, roof=ROOF,
          storey=STOREY, thick=0.45, pitch=0.42, shutters=SHUTTER, door=SHUTTER, foot=None,
          pilaster=0.0, balconies=False, shop=False, barn=False, plain=False, smokes=None,
          seed=1, more=None):
    clear()
    a, b = long / 2, wide / 2
    plan = Layout(a - thick, b - thick, floors, storey)
    layout(plan)
    plan.check(name)
    parapet = 0.35 if kind == "flat" else 0
    top = floors * storey
    tall = top + parapet
    rise = 0 if kind == "flat" else pitch * (a if across else b)
    gable = tall + rise if kind == "gable" else None

    def drawn(wide_, high, n, eaves=True):
        return front(wide_, high, wash, seed=seed + n, stone=CONCRETE if plain else FRAME,
                     foot=foot, pilaster=pilaster, cornice=0.12 if eaves and not plain else 0)

    ends = {"front": across, "back": across, "right": not across, "left": not across}
    sizes = {"front": long, "back": long, "right": wide, "left": wide}
    pics = {w: drawn(sizes[w], gable if gable and ends[w] else tall, n,
                     eaves=not (gable and ends[w]))
            for n, w in enumerate(("front", "back", "right", "left"))}
    entry = plan.entry
    for w, f in pics.items():
        for s in range(floors):
            z = s * storey
            opening = (*entry, 0.8 if barn else DOOR / 2)
            for x, key, small in bays(plan, w, s, opening if w == "front" and s == 0 else None):
                shopped = shop and w == "front" and s == 0
                if barn:
                    f.window(x, z + 2.0, 0.5, 0.5, bars=(1, 1))
                elif shopped:
                    f.door(x, 1.1, 2.4, DARK_TIMBER, arched=True)
                elif small:
                    f.window(x, z + 1.5, 0.6, 0.6, bars=(1, 1), framed=0.05,
                             shut=False, lit=None)
                elif plain:
                    f.window(x, z + 0.9, 1.2, 1.2, balcony=balconies and s > 0 and w == "front",
                             bars=(2, 1), framed=0.04)
                elif balconies and s > 0 and w == "front":
                    f.window(x, z + 0.12, 0.9, 2.1, shutters=shutters, balcony=True, bars=(2, 4))
                else:
                    f.window(x, z + 0.9, 0.9, 1.4, shutters=shutters, bars=(2, 3))
    if barn:
        pics["front"].door(entry[1], 1.6, 2.4, door, arched=True, entered=True)
    else:
        pics["front"].door(entry[1], DOOR, DOOR_HIGH + 0.3, door, light=not plain, entered=True)
    # where along each wall a partition meets it
    meets = {"front": [], "back": [], "right": [], "left": []}
    A, B = plan.A, plan.B
    boxes = [r[0] for r in plan.rooms.values()]
    for w, k, edge, u in (("front", 0, lambda r: r[1] <= -B + 1e-6, lambda x: x + a),
                          ("back", 0, lambda r: r[3] >= B - 1e-6, lambda x: a - x),
                          ("right", 1, lambda r: r[2] >= A - 1e-6, lambda y: y + b),
                          ("left", 1, lambda r: r[0] <= -A + 1e-6, lambda y: b - y)):
        stretches = sorted((bx[k], bx[k + 2]) for bx in boxes if edge(bx))
        for (_, e0), (s1, _) in zip(stretches, stretches[1:]):
            g = sorted((u(e0), u(s1)))
            meets[w].append(tuple(g))
    gaps = [(s * storey - SLAB, s * storey) for s in range(1, floors)] + [(top - 0.02, tall)]
    cuts = [FLOOR] + [z for g in gaps for z in g]
    walls = shell(thick)
    walls.wall("front", (-a, -b), (a, -b), tall, limed("front", pics["front"]), pics["front"],
               top=gable if across else None, cuts=cuts, gaps=gaps, meets=meets["front"])
    walls.wall("back", (a, b), (-a, b), tall, limed("back", pics["back"]), pics["back"],
               top=gable if across else None, cuts=cuts, gaps=gaps, meets=meets["back"])
    ends = paired("side", pics["right"], pics["left"])
    walls.wall("right", (a, -b), (a, b), tall, ends, pics["right"],
               top=None if across else gable, cuts=cuts, gaps=gaps, meets=meets["right"],
               span=(0, 0.5))
    walls.wall("left", (-a, b), (-a, -b), tall, ends, pics["left"],
               top=None if across else gable, cuts=cuts, gaps=gaps, meets=meets["left"],
               span=(0.5, 1))
    cubes = inside(plan, top, pics["front"], door, b, thick)
    plaster = walls.done(CONCRETE if plain else FRAME,
                         [o for row in cubes for o in row.values()])
    furnish(plan, top, cubes, plaster)
    if kind == "flat":
        slab = tall - parapet
        clad(shaped("roof", [(-a, -b, slab), (a, -b, slab), (a, b, slab), (-a, b, slab)],
                    [(0, 1, 2, 3)], pictured("roof", speckled(CONCRETE, 128), rough=0.9)),
             2 * max(a, b) + 0.2)
    else:
        roofed("roof", a, b, tall, rise, roof, gabled=kind == "gable", across=across)
    if smokes:
        x0, y0, x1, y1 = plan.box(smokes)
        chimney((x0 + x1) / 2, (y0 + 2 * y1) / 3, tall + 0.05, tall + rise + 0.6, wash or WHITE,
                roof)
    if more:
        more(a, b, tall, rise)
    export(name)
    print("%s: %.1f by %.1f m, %d storeys of %d rooms: %s; %s" % (
        name, long, wide, floors, len(plan.rooms),
        ", ".join(plan.rooms[k][1][0] for k in plan.rooms),
        ", ".join("a straight flight" if len(f[2]) == 2 else "two flights over a landing"
                  if any(f[3]) else "winders" for f in plan.flights) or "no flight"))


# the material of two walls' pictures side by side in one image, the first on its left half
def paired(name, f, g):
    rows = np.concatenate([f.rows(), g.rows()], axis=1)
    lit = np.concatenate([f.glows(), g.glows()], axis=1)
    cut = f.washed or bool((f.alpha == 0).any()) or bool((g.alpha == 0).any())
    return pictured(name, rows, cut=cut, rough=0.9,
                    lit=lit if f.lit.any() or g.lit.any() else None)


# a house's rooms as plan lays them, told by empties, a storey a row of {key: its cube}: each its
# cube and its lamp hung from its ceiling clear of a flight climbing through it; the door f's
# entry is, its leaf of that colour hung in it by its left in a front wall thick thick; a doorway
# a storey between two rooms, and each flight's first leg, its turns and its head
def inside(plan, top, f, door, b, thick):
    rows = []
    for s in range(plan.floors):
        z, over = plan.levels(s, top)
        row = {}
        for key, (box, names, _) in plan.rooms.items():
            x0, y0, x1, y1 = box
            row[key] = cube("room.%d.%s" % (s, names[s]), ((x0 + x1) / 2, (y0 + y1) / 2,
                                                         (z + over) / 2),
                            ((x1 - x0) / 2, (y1 - y0) / 2, (over - z) / 2))
            # under the ceiling, the nearest its middle clear of a hole over it by half a metre
            holes = plan.holes(s + 1, key)
            mid = ((x0 + x1) / 2, (y0 + y1) / 2)
            spots = [(x0 + (i + 0.5) * 0.1, y0 + (j + 0.5) * 0.1)
                     for i in range(int((x1 - x0) / 0.1)) for j in range(int((y1 - y0) / 0.1))]
            spots = [q for q in spots if not any(c[0] - 0.5 < q[0] < c[2] + 0.5 and
                                                 c[1] - 0.5 < q[1] < c[3] + 0.5 for c in holes)]
            at = min(spots or [mid], key=lambda q: (math.hypot(q[0] - mid[0], q[1] - mid[1]), q))
            bpy.ops.object.empty_add(location=(at[0], at[1], over - 0.22))
            bpy.context.active_object.name = "lamp.%d.%s" % (s, names[s])
        rows.append(row)
    for s, ka, kb, at in plan.doors:
        k, e0, e1, _, _ = meeting(plan.box(ka), plan.box(kb))
        z = plan.levels(s, top)[0]
        mid = (e0 + e1) / 2
        place = (mid, at) if k == 0 else (at, mid)
        half = ((e1 - e0) / 2, DOOR / 2) if k == 0 else (DOOR / 2, (e1 - e0) / 2)
        cube("door.%d.%s.%s" % (s, ka, kb), (place[0], place[1], z + DOOR_HIGH / 2),
             (half[0], half[1], DOOR_HIGH / 2))
    for s, key, points, landings, wide in plan.flights:
        z0, z1 = plan.levels(s, top)[0], (s + 1) * plan.storey
        p, q = points[0], points[1]
        u = way(p, q)
        long = math.hypot(q[0] - p[0], q[1] - p[1])
        leg = cube("stairs.%d.%s" % (s, key), ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2,
                                               (z0 + z1) / 2),
                   (long / 2, wide / 2, (z1 - z0) / 2))
        leg.rotation_euler = (0, 0, math.atan2(u[1], u[0]))
        for k, at in enumerate(points[1:], 1):
            bpy.ops.object.empty_add(location=(at[0], at[1], z1))
            hung(bpy.context.active_object, leg).name = "%d.%d%s" % (
                s, k, ".landing" if landings[k] else "")
    x0, x1, _, high = f.entry
    deep = 0.025
    leaf = shaped("leaf", [
        (0, -deep, 0), (x1 - x0, -deep, 0), (x1 - x0, deep, 0), (0, deep, 0),
        (0, -deep, high), (x1 - x0, -deep, high), (x1 - x0, deep, high), (0, deep, high),
    ], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)],
        paint("door", door, rough=0.7))
    leaf.location = (x0, -b + thick / 2, 0)
    cube("door.front", ((x0 + x1) / 2, -b + thick / 2, high / 2),
         ((x1 - x0) / 2, thick / 2, high / 2))
    return rows


# what stands in a house's rooms, each tied to its room: a floor of boards a storey with the
# ceiling of the one below under it, open over a flight climbing to it, the sides of the hole and
# the walls' faces between the ceiling and the floor round it, a balustrade round it but where a
# flight is come off or gone onto; the partitions' faces, a room each, their doorways' reveals and
# thresholds in halves and their feet; and the flights with their landings and rails
def furnish(plan, top, cubes, plaster):
    boards = paint("boards", (150, 112, 74), rough=0.85)
    ceiling = paint("ceiling", (240, 236, 226), rough=0.95)
    timber = paint("treads", TIMBER, rough=0.7)
    risers = paint("risers", (236, 230, 216), rough=0.9)
    rail = paint("rail", DARK_TIMBER, rough=0.6)
    A, B = plan.A, plan.B
    for s in range(plan.floors):
        z, over = plan.levels(s, top)
        base = 0 if s == 0 else z
        for key, (box, _, _) in plan.rooms.items():
            room = cubes[s][key]
            holes = plan.holes(s, key)
            hung(polygons("floor", [flat(c, z) for c in holed(box, holes)], boards), room)
            hung(polygons("ceiling", [flat(c, over, up=False)
                                      for c in holed(box, plan.holes(s + 1, key))], ceiling),
                 room)
            if holes:
                below = plan.levels(s - 1, top)[1]
                free, walled = edges(box, holes)
                sides = [facing([(p[0], p[1], below), (q[0], q[1], below), (q[0], q[1], z),
                                 (p[0], p[1], z)], (d[0], d[1], 0)) for p, q, d in free + walled]
                hung(polygons("slab", sides, plaster), room)
                opened = []
                for fs, fk, points, _, wide in plan.flights:
                    if fk != key:
                        continue
                    if fs == s - 1:
                        opened.append((points[-1], way(points[-2], points[-1]), wide))
                    if fs == s:
                        opened.append((points[0], way(points[0], points[1]), wide))
                guard = []
                for p, q in guarded(free, opened):
                    guard += balustrade(p, q, z)
                if guard:
                    hung(polygons("balustrade", guard, rail), room)
            # its partitions' faces, each side of it not against the house's walls
            x0, y0, x1, y1 = box
            faces = []
            for k, edge, lo, hi, out, outer in ((0, x0, y0, y1, 1, -A), (0, x1, y0, y1, -1, A),
                                                (1, y0, x0, x1, 1, -B), (1, y1, x0, x1, -1, B)):
                if abs(edge - outer) < 1e-6:
                    continue
                cut = []
                for ds, da, db, at in plan.doors:
                    if ds != s or key not in (da, db):
                        continue
                    m = meeting(plan.box(da), plan.box(db))
                    if m[0] == k and (abs(m[1] - edge) < 1e-6 or abs(m[2] - edge) < 1e-6):
                        cut.append((at - DOOR / 2 - lo, at + DOOR / 2 - lo, 0,
                                    z - base + DOOR_HIGH))
                way_in = (out, 0, 0) if k == 0 else (0, out, 0)
                for u0, u1, v0, v1 in pierced(hi - lo, over - base, cut):
                    corners = [(lo + u0, base + v0), (lo + u1, base + v0), (lo + u1, base + v1),
                               (lo + u0, base + v1)]
                    face = [(edge, u, v) if k == 0 else (u, edge, v) for u, v in corners]
                    faces.append(facing(face, way_in))
            hung(polygons("partition", faces, plaster), room)
        # the doorways' reveals and thresholds, each half of the room on its side
        for ds, da, db, at in plan.doors:
            if ds != s:
                continue
            k, e0, e1, _, _ = meeting(plan.box(da), plan.box(db))
            mid = (e0 + e1) / 2
            first = da if plan.box(da)[k + 2] <= e0 + 1e-6 else db
            for key, c0, c1 in ((first, e0, mid), (db if first == da else da, mid, e1)):
                pt = lambda across, along, up: ((across, along, up) if k == 0
                                                else (along, across, up))
                d0, d1, high = at - DOOR / 2, at + DOOR / 2, z + DOOR_HIGH
                faces = [
                    facing([pt(c0, d0, z), pt(c1, d0, z), pt(c1, d0, high), pt(c0, d0, high)],
                           (0, 1, 0) if k == 0 else (1, 0, 0)),
                    facing([pt(c0, d1, z), pt(c1, d1, z), pt(c1, d1, high), pt(c0, d1, high)],
                           (0, -1, 0) if k == 0 else (-1, 0, 0)),
                    facing([pt(c0, d0, high), pt(c1, d0, high), pt(c1, d1, high),
                            pt(c0, d1, high)], (0, 0, -1)),
                ]
                hung(polygons("doorway", faces, plaster), cubes[s][key])
                hung(polygons("threshold", [facing([pt(c0, d0, z), pt(c1, d0, z), pt(c1, d1, z),
                                                    pt(c0, d1, z)], (0, 0, 1))], boards),
                     cubes[s][key])
    # the partitions' feet on the ground, under what the rooms leave
    feet = [flat(c, 0, up=False) for c in holed((-A, -B, A, B), [r[0] for r in
                                                                 plan.rooms.values()])]
    if feet:
        hung(polygons("partition", feet, plaster), next(iter(cubes[0].values())))
    for s, key, points, landings, wide in plan.flights:
        z0, z1 = plan.levels(s, top)[0], (s + 1) * plan.storey
        box, room = plan.box(key), cubes[s][key]
        solid = s == 0
        parts = []
        if not any(landings):
            n = math.ceil((z1 - z0) / RISER - 1e-9)
            parts.append(flight(points, wide, n, z0, z1, box, solid))
        else:
            # two legs either side of a landing level halfway up
            h = wide / 2
            u0, u2 = way(points[0], points[1]), way(points[2], points[3])
            up_to = (points[1][0] - u0[0] * h, points[1][1] - u0[1] * h)
            off = (points[2][0] + u2[0] * h, points[2][1] + u2[1] * h)
            c0 = math.hypot(up_to[0] - points[0][0], up_to[1] - points[0][1])
            c2 = math.hypot(points[3][0] - off[0], points[3][1] - off[1])
            zm = z0 + (z1 - z0) * c0 / (c0 + c2)
            n0 = math.ceil((zm - z0) / RISER - 1e-9)
            n2 = math.ceil((z1 - zm) / RISER - 1e-9)
            parts.append(flight([points[0], up_to], wide, n0, z0, zm, box, solid))
            parts.append(flight([off, points[3]], wide, n2, zm, z1, box, solid))
            xs = [p[0] + sx * h for p in points[1:3] for sx in (-1, 1)]
            ys = [p[1] + sy * h for p in points[1:3] for sy in (-1, 1)]
            landing = [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)),
                       (min(xs), max(ys))]
            faces = prism_of(landing, z0 if solid else zm - SOFFIT - 0.05, zm, box,
                             bottom=not solid)
            parts.append(([faces[0]], faces[1:], []))
        hung(polygons("treads", [f for t, _, _ in parts for f in t], timber), room)
        hung(polygons("risers", [f for _, r, _ in parts for f in r], risers), room)
        rails = [f for _, _, r in parts for f in r]
        if rails:
            hung(polygons("rails", rails, rail), room)


# a porch of tiles before a house's front on timber brackets out of its wall: posts standing
# before its door would be its own outline on its threshold, which bars the door
def porch(a, b, tall, rise):
    deep, high = 1.5, 2.85
    mat, span = tiles(OLD_ROOF, 2 * a + 0.2)
    slope = shaped("porch", [(-a, -b - deep, high - 0.3), (a, -b - deep, high - 0.3),
                             (a, -b, high), (-a, -b, high)], [(0, 1, 2, 3)], mat)
    clad(slope, span)
    timber = paint("bracket", DARK_TIMBER, rough=0.9)
    # each a beam under the tiles and a strut from the wall under it, all of it over a walker's
    # head (Spec.Clear)
    for x in (-a + 0.15, -a / 3, a / 3, a - 0.15):
        box((x, -b - deep / 2, high - 0.28), (0.12, deep, 0.12), timber)
        strut = math.hypot(0.75, 0.38)
        bar((x, -b - 0.375, high - 0.53), strut, 0.045, timber,
            (math.atan2(0.75, 0.38) + math.pi, 0, 0))


# the tower a manor watches the ships from, over its corner from its walls' tops, washed as its
# walls are
def lookout():
    def more(a, b, tall, rise):
        side, high = 3.0, tall + 3.2
        f = front(side, high - tall, None, seed=71, pilaster=0.14)
        f.window(0, high - tall - 2.0, 0.9, 1.4, shutters=SHUTTER, shut=False)
        x, y = a - side / 2, b - side / 2
        fronted(box((x, y, (tall + high) / 2), (side, side, high - tall), limed("tower", f)))
        roofed("cap", side / 2, side / 2, high, 1.0, ROOF, at=(x, y))
    return more


# the stack of a sugar mill's boiler, of brick, from its walls' tops to so many metres up
STACK = 16.0


def stack(a, b, tall, rise):
    brick = pictured("brick", tiled((166, 90, 68), 64, 32, 8), rough=0.9)
    o = post(a - 1.2, b - 1.0, tall, STACK, 0.75, 0.5, brick, sides=8)
    wrapped(o, turns=2, aligned=True)
    post(a - 1.2, b - 1.0, STACK, STACK + 0.25, 0.62, 0.62, paint("rim", CANTARIA), sides=8)


# a house of Santana: thatch from its ridge to the ground either side, its front white over a
# red plinth, its red door and its windows framed in blue; 7 m long, 4.64 m wide and 4.4 m to its
# ridge, as the island's are on the average
def santana():
    clear()
    half, deep, apex = 2.32, 3.5, 4.4
    for name, seed in (("front", 81), ("back", 82)):
        f = front(2 * half, apex, WHITE, seed=seed, stone=ROYAL, plinth=0.42, foot=OXBLOOD,
                  cornice=0)
        if name == "front":
            f.door(0, 0.8, 1.85, OXBLOOD, light=True, lit=False)
            f.window(-1.15, 0.8, 0.44, 0.52, shutters=SHUTTER, bars=(2, 2), shut=False)
            f.window(1.15, 0.8, 0.44, 0.52, shutters=SHUTTER, bars=(2, 2), shut=False)
        f.window(0, 2.65, 0.5, 0.6, shutters=OXBLOOD, shut=True)
        f.rake(0, apex, THATCH, 0.42)
        f.rake(0, apex, shade(THATCH, 0.8), 0.14)
        mat = limed(name, f)
        y = -deep if name == "front" else deep
        ends = [(-half, y, 0), (half, y, 0), (0, y, apex)]
        if name == "back":
            ends = [ends[1], ends[0], ends[2]]
        shaped(name, ends, [(0, 1, 2)], mat, uvs=[[(0, 0), (1, 0), (0.5, 1)]])
    thatch = pictured("thatch", ridged(THATCH, 128, 7), rough=1.0)
    out, far, low, top = half + 0.12, deep + 0.3, 0.22, apex + 0.22
    clad(shaped("roof", [(-out, far, low), (-out, -far, low), (0, -far, top), (0, far, top),
                         (out, -far, low), (out, far, low)], [(0, 1, 2, 3), (4, 5, 3, 2)],
                thatch), 2 * far + 0.2)
    export("casa-santana")


# a byre of the hills: walls of basalt laid dry under a steep roof of thatch, 4.4 by 3.2 m
def palheiro():
    clear()
    a, b, tall, rise = 2.2, 1.6, 1.8, 1.6
    rock = (118, 112, 106)
    street = front(2 * a, tall, rock, seed=91, plinth=0, cornice=0, coursed=True)
    street.frame = DARK_TIMBER
    street.door(0, 1.0, 1.6, TIMBER)
    back = front(2 * a, tall, rock, seed=92, plinth=0, cornice=0, coursed=True)
    side = front(2 * b, tall + rise, rock, seed=93, plinth=0, cornice=0, coursed=True)
    side.frame = DARK_TIMBER
    side.window(0, tall + 0.2, 0.4, 0.5, bars=(1, 1), framed=0.06, lit=False)
    wall("front", (-a, -b), (a, -b), tall, limed("front", street))
    wall("back", (a, b), (-a, b), tall, limed("back", back))
    ends = limed("side", side)
    wall("right", (a, -b), (a, b), tall, ends, top=tall + rise)
    wall("left", (-a, b), (-a, -b), tall, ends, top=tall + rise)
    clad(shaped("roof", *thatched(a, b, tall, rise, 0.3)),
         2 * (a + 0.3) + 0.2)
    export("palheiro")


# the points and faces of a gabled roof of thatch over walls 2a by 2b, their tops at eave, its
# ridge rise over them along x, hanging over by over
def thatched(a, b, eave, rise, over):
    low, top = eave - over * rise / b, eave + rise
    far, side = a + over, b + over
    points = [(-far, -side, low), (far, -side, low), (far, 0, top), (-far, 0, top),
              (-far, side, low), (far, side, low)]
    return points, [(0, 1, 2, 3), (5, 4, 3, 2)], pictured("thatch", ridged(THATCH, 64, 9),
                                                         rough=1.0)


# a chapel of a nave 9 long and 5.5 wide, its walls 5 high under a tiled roof, its tower at its
# west end over the door, running along x
def chapel():
    clear()
    a, b, eave, rise = 4.5, 2.75, 5.0, 1.9
    wall = pictured("wall", walled(3, eave))
    for x in (-3, 0, 3):
        fronted(box((x, 0, eave / 2), (3, 2 * b, eave), wall))
    lime = paint("lime", WALL)
    roofed("roof", a, b, eave, rise, ROOF, gabled=True, over=0.25)
    shaped("gables", [(-a, -b, eave), (-a, b, eave), (-a, 0, eave + rise), (a, -b, eave),
                      (a, b, eave), (a, 0, eave + rise)], [(0, 2, 1), (3, 4, 5)], lime)
    side, high = 2.6, 11.0
    side_pic = pictured("tower", towered(side, high))
    fronted(box((-a + 0.2, 0, high / 2), (side, side, high), side_pic))
    spire = post(-a + 0.2, 0, high, high + 2.4, side * 0.75, 0.04,
                 pictured("spire", tiled(BASALT, 32, 4, 4)), sides=4)
    wrapped(spire, turns=4, aligned=True)
    spire.rotation_euler = (0, 0, math.pi / 4)
    iron = paint("iron", IRON, metal=1.0)
    box((-a + 0.2, 0, high + 2.75), (0.08, 0.08, 0.7), iron)
    box((-a + 0.2, 0, high + 2.85), (0.08, 0.45, 0.08), iron)
    export("chapel")


# a parish church: its nave 22 by 9 m along x under tiles, its walls 8 m high, its front a gable
# with a round window over the door, its tower at the front's corner 18 m high under a spire of
# glazed tiles
def igreja():
    clear()
    a, b, tall, rise = 11.0, 4.5, 8.0, 3.0
    west = front(2 * b, tall + rise, WHITE, seed=101, stone=CANTARIA, pilaster=0.45, cornice=0)
    west.door(0, 1.8, 3.4, SHUTTER, arched=True, framed=0.2)
    west.rgb[west.round(0, 6.6, 0.9, half=False)] = np.asarray(CANTARIA, np.float32)
    west.rgb[west.round(0, 6.6, 0.7, half=False)] = np.asarray(GLASS, np.float32)
    west.lit[west.round(0, 6.6, 0.7, half=False)] = np.asarray(LAMPLIGHT, np.float32)
    west.rake(tall, tall + rise, CANTARIA, 0.3)
    east = front(2 * b, tall + rise, WHITE, seed=102, stone=CANTARIA, pilaster=0.45, cornice=0)
    east.rake(tall, tall + rise, CANTARIA, 0.3)
    side = front(2 * a, tall, WHITE, seed=103, stone=CANTARIA, pilaster=0.45)
    for x in (-6.5, -2.0, 2.5, 7.0):
        side.fill(x - 0.75, x + 0.75, 3.6, 6.0, CANTARIA)
        side.rgb[side.round(x, 6.0, 0.75)] = np.asarray(CANTARIA, np.float32)
        side.panes(x, 3.75, 1.2, 2.25, (2, 4), True)
        side.rgb[side.round(x, 6.0, 0.6)] = np.asarray(GLASS, np.float32) * 1.1
        side.lit[side.round(x, 6.0, 0.6)] = np.asarray(LAMPLIGHT, np.float32)
    nave = limed("side", side)
    wall("front", (-a, b), (-a, -b), tall, limed("west", west), top=tall + rise)
    wall("back", (a, -b), (a, b), tall, limed("east", east), top=tall + rise)
    wall("south", (-a, -b), (a, -b), tall, nave)
    wall("north", (a, b), (-a, b), tall, nave)
    roofed("roof", a, b, tall, rise, ROOF, gabled=True, over=0.3)
    side_, high = 4.4, 18.0
    x, y = -a - side_ / 2 + 0.3, -b + side_ / 2
    fronted(box((x, y, high / 2), (side_, side_, high),
                pictured("tower", towered(side_, high, 24))))
    spire = post(x, y, high, high + 4.5, side_ * 0.72, 0.05,
                 pictured("spire", tiled(WHITE, 64, 16, 16), rough=0.4), sides=4)
    wrapped(spire, turns=4, aligned=True)
    spire.rotation_euler = (0, 0, math.pi / 4)
    iron = paint("iron", IRON, metal=1.0)
    box((x, y, high + 5.0), (0.1, 0.1, 1.0), iron)
    box((x, y, high + 5.15), (0.1, 0.6, 0.1), iron)
    export("igreja")


# a fort of the coast, 16 m square: walls 6 m high washed yellow under a parapet of merlons, a
# terrace within them, a sentry's turret over one corner
def forte():
    clear()
    a, tall, deck = 8.0, 6.0, 5.0
    mats = []
    for k in range(2):
        f = front(2 * a, tall, FORT, seed=111 + k, stone=CANTARIA, plinth=0.9, pilaster=0.6,
                  cornice=0)
        f.stone(-a, a, deck - 0.2, deck + 0.2, CANTARIA, course=0.4, block=1.0)
        x = -a + 1.0
        while x < a - 1.0:
            f.gap(x, x + 0.8, tall - 0.8, tall)
            x += 1.8
        if k == 0:
            f.door(0, 2.4, 3.0, DARK_TIMBER, arched=True, framed=0.25)
        mats.append(limed("gate" if k == 0 else "wall", f))
    wall("front", (-a, -a), (a, -a), tall, mats[0])
    wall("right", (a, -a), (a, a), tall, mats[1])
    wall("back", (a, a), (-a, a), tall, mats[1])
    wall("left", (-a, a), (-a, -a), tall, mats[1])
    clad(shaped("deck", [(-a, -a, deck), (a, -a, deck), (a, a, deck), (-a, a, deck)],
                [(0, 1, 2, 3)], pictured("deck", speckled(STONE, 128), rough=0.9)), 2 * a + 0.2)
    wash = paint("turret", FORT, rough=0.9)
    post(a - 0.2, -a + 0.2, deck - 1.5, deck + 2.6, 1.2, 1.2, wash, sides=8)
    post(a - 0.2, -a + 0.2, deck + 2.6, deck + 3.8, 1.35, 0.05, paint("cone", OLD_ROOF, rough=0.8),
         sides=8)
    export("forte")


# a lighthouse: a keeper's house under tiles and over its back, from its walls' tops, a white
# tower 14 m high to the top of its cap, its lantern under a red cap: a tower standing on the
# ground would lie in the house's outline under its eaves, which its rooms are hung by
def farol():
    def more(a, b, tall, rise):
        white = paint("shaft", WHITE, rough=0.8)
        x, y = 0, b - 1.5
        post(x, y, tall, 11.6, 1.4, 1.15, white, sides=12)
        post(x, y, 11.6, 11.85, 1.55, 1.55, paint("gallery", CANTARIA), sides=12)
        post(x, y, 11.85, 13.25, 0.85, 0.85, paint("lantern", GLOW, glows=True), sides=12)
        post(x, y, 13.25, 14.0, 1.0, 0.05, paint("cap", OXBLOOD, rough=0.4), sides=12)
    house("farol", 8.0, 6.0, 1, keeper, WHITE, door=OXBLOOD, seed=121, more=more)


# the layouts of the island's houses, each laying out a Layout as the real ones are: each room a
# box of the frame within the walls, a partition between two beside each other

# a one-storey house of the hills: a kitchen it is entered by, the hearth's room, and two
# bedrooms off it
def elementar(p, m=0.45):
    A, B, h = p.A, p.B, PARTITION / 2
    p.room("kitchen", (-A, -B, m - h, B))
    p.room("front", (m + h, -B, A, -h), "bedroom")
    p.room("back", (m + h, h, A, B), "bedroom")
    p.door("kitchen", "front", -B / 2)
    p.door("kitchen", "back", B / 2)
    p.enter("kitchen", -1.6)


# a fisherman's house: as one of the hills, smaller
def pescador(p):
    elementar(p, 0.2)
    p.entry = ("kitchen", -1.3)


# a house under a porch: a sala it is entered by from the porch, the kitchen behind it, a
# bedroom either side
def alpendre(p):
    A, B, h, w = p.A, p.B, PARTITION / 2, 1.5
    p.room("sala", (-w + h, -B, w - h, 0.3 - h))
    p.room("kitchen", (-w + h, 0.3 + h, w - h, B))
    p.room("west", (-A, -B, -w - h, B), "bedroom")
    p.room("east", (w + h, -B, A, B), "bedroom")
    p.door("sala", "kitchen", 0.0)
    p.door("sala", "west", -1.2)
    p.door("sala", "east", -1.2)
    p.enter("sala", 0.0)


# a sobrado: a stair hall at its east end and a straight flight up it against the end wall, the
# workshop at the front, entered from the street, the cellar and the kitchen behind it on the
# ground, the sala and two bedrooms over them
def sobrado(p):
    straightened(p, ("workshop", "sala"), ("cellar", "bedroom"), ("kitchen", "bedroom"))
    p.enter("front", -1.0)


# a house of two storeys whose straight flight climbs a stair hall at its east end, from a strip
# of floor at the front to one at the back: a room across the front and two behind it, each a
# storey; doorways off the hall at the flight's foot below and its head above, the hall's floor
# there whole, never beside the flight
def straightened(p, front, west, east, wall=2.8):
    A, B, h = p.A, p.B, PARTITION / 2
    p.room("hall", (wall, -B, A, B), "hall", "landing")
    p.room("front", (-A, -B, wall - 2 * h, 0.4), *front)
    p.room("w.back", (-A, 0.4 + 2 * h, -0.7, B), *west)
    p.room("e.back", (-0.7 + 2 * h, 0.4 + 2 * h, wall - 2 * h, B), *east)
    p.straight(0, "hall", 1, 1, A - FLIGHT / 2, -B + 1.07)
    p.door("hall", "front", -B + 0.53, storeys=[0])
    p.door("hall", "e.back", B - 0.53, storeys=[1])
    p.door("front", "w.back", -2.4)
    p.door("front", "e.back", 1.0)


# a village shop and the dwelling over it: the shop at the front, its store and kitchen behind
# it, a stair hall at its end and a straight flight up it to the sala over the shop and the
# bedrooms, the shop entered from the street
def venda(p):
    straightened(p, ("shop", "sala"), ("store", "bedroom"), ("kitchen", "bedroom"))
    p.enter("front", -1.0)


# a manor of two storeys: a hall through its middle, two flights over a landing at its back
# from its floor to the upper one, and two rooms either side of it a storey, each entered from
# the hall
def quinta(p):
    A, B, h, w = p.A, p.B, PARTITION / 2, 1.15
    p.room("hall", (-w, -B, w, B), "hall", "landing")
    p.room("w.front", (-A, -B, -w - 2 * h, -0.6), "sala", "bedroom")
    p.room("w.back", (-A, -0.6 + 2 * h, -w - 2 * h, B), "store", "bedroom")
    p.room("e.front", (w + 2 * h, -B, A, -0.6), "dining", "bedroom")
    p.room("e.back", (w + 2 * h, -0.6 + 2 * h, A, B), "kitchen", "study")
    p.dogleg(0, "hall", 1, 1, -w + FLIGHT / 2, w - FLIGHT / 2, B, wide=FLIGHT)
    for side in ("w", "e"):
        p.door("hall", side + ".front", -2.0)
        p.door("hall", side + ".back", 0.2)
    p.door("e.front", "e.back", 3.1, storeys=[0])
    p.enter("hall", 0.0)


# a house of today: a stair hall at its east end and a straight flight up it, the living room
# and the dining room at the front, the dining room entered from the street, the kitchen, a
# washroom and a utility room behind them, bedrooms and a bathroom over them
def moderna(p):
    A, B, h, e = p.A, p.B, PARTITION / 2, 3.4
    p.room("hall", (e, -B, A, B), "hall", "landing")
    p.room("w.front", (-A, -B, -0.52 - h, 0.0), "living", "bedroom")
    p.room("w.back", (-A, 2 * h, -0.52 - h, B), "kitchen", "bedroom")
    p.room("e.front", (-0.52 + h, -B, e - 2 * h, -0.2), "dining", "bedroom")
    p.room("e.mid", (-0.52 + h, -0.2 + 2 * h, e - 2 * h, 1.5), "washroom", "bathroom",
           small=True)
    p.room("e.back", (-0.52 + h, 1.5 + 2 * h, e - 2 * h, B), "utility", "study")
    p.straight(0, "hall", 1, 1, A - FLIGHT / 2, -B + 1.07)
    p.door("hall", "e.front", -B + 0.53, storeys=[0])
    p.door("hall", "e.back", B - 0.75, storeys=[1])
    p.door("e.front", "w.front", -2.0)
    p.door("e.front", "e.mid", 1.4)
    p.door("e.mid", "e.back", 1.4)
    p.door("w.front", "w.back", -2.6)
    p.door("e.back", "w.back", 2.6, storeys=[1])
    p.enter("e.front", 1.4)


# a family house of three storeys, deep, its gable to the street: a hall through it, two flights
# over a landing at its back from each storey to the next, three rooms either side, the middle
# one entered from the hall and the back one through it
def moradia(p):
    A, B, h, w = p.A, p.B, PARTITION / 2, 1.05
    p.room("hall", (-w, -B, w, B), "hall", "landing")
    for side, k in (("w", -1), ("e", 1)):
        x0, x1 = sorted((k * (w + 2 * h), k * A))
        names = {"w": (("sala", "bedroom"), ("dining", "bathroom"), ("kitchen", "bedroom")),
                 "e": (("study", "bedroom"), ("washroom", "bedroom"), ("store", "bedroom"))}
        front, mid, back = names[side]
        p.room(side + ".front", (x0, -B, x1, -1.2), *front)
        p.room(side + ".mid", (x0, -1.2 + 2 * h, x1, 1.6), *mid)
        p.room(side + ".back", (x0, 1.6 + 2 * h, x1, B), *back)
        p.door("hall", side + ".front", -3.0)
        p.door("hall", side + ".mid", 0.3)
        p.door(side + ".mid", side + ".back", k * 2.6)
    for s in range(p.floors - 1):
        p.dogleg(s, "hall", 1, 1, -w + FLIGHT / 2, w - FLIGHT / 2, B, wide=FLIGHT)
    p.enter("hall", 0.0)


# a town house, narrow and deep: its shop at the front and the sala and a bedroom over it, a
# stair hall across its middle, two flights over a landing against its side from each storey to
# the next, the store, the kitchen and a bedroom behind it and a washroom or a bathroom by them
def predio(p):
    A, B, h, d = p.A, p.B, PARTITION / 2, 1.05
    p.room("hall", (-A, -d, A, d), "hall", "landing")
    p.room("front", (-A, -B, A, -d - 2 * h), "shop", "sala", "bedroom")
    p.room("w.back", (-A, d + 2 * h, 1.08, B), "store", "kitchen", "bedroom")
    p.room("e.back", (1.2, d + 2 * h, A, B), "washroom", "bathroom", "bathroom", small=True)
    for s in range(p.floors - 1):
        p.dogleg(s, "hall", 0, -1, -d + FLIGHT / 2, d - FLIGHT / 2, -A, wide=FLIGHT)
    p.door("hall", "front", 1.6)
    p.door("hall", "w.back", 0.6)
    p.door("hall", "e.back", 2.15)
    p.enter("front", -1.2)


# a block of flats of three storeys: a stair hall through its middle, two flights 1.2 m wide over
# a landing at its back from each storey to the next, and a flat either side of it a storey, each
# entered from the stair hall into its own hall: two bedrooms, a living room with its kitchen and
# a bathroom in the west one, one bedroom in the east one
def bloco(p):
    A, B, h, w = p.A, p.B, PARTITION / 2, 1.25
    p.room("stairs", (-w, -B, w, B), "stair-hall")
    p.room("w.living", (-A, -B, -w - 2 * h, -1.2 - 2 * h), "w-living")
    p.room("w.hall", (-5.0, -1.2, -w - 2 * h, 1.2), "w-hall")
    p.room("w.bed1", (-A, -1.2, -5.0 - 2 * h, B), "w-bedroom")
    p.room("w.bed2", (-5.0, 1.2 + 2 * h, -2.9, B), "w-bedroom")
    p.room("w.bath", (-2.9 + 2 * h, 1.2 + 2 * h, -w - 2 * h, B), "w-bathroom", small=True)
    p.room("e.living", (w + 2 * h, -B, A, -1.2 - 2 * h), "e-living")
    p.room("e.hall", (w + 2 * h, -1.2, 5.0, 2.4), "e-hall")
    p.room("e.bed", (5.0 + 2 * h, -1.2, A, B), "e-bedroom")
    p.room("e.bath", (w + 2 * h, 2.4 + 2 * h, 5.0, B), "e-bathroom", small=True)
    for s in range(p.floors - 1):
        p.dogleg(s, "stairs", 1, 1, -w + HALL_FLIGHT / 2, w - HALL_FLIGHT / 2, B)
    p.door("stairs", "w.hall", 0.0)
    p.door("stairs", "e.hall", 0.0)
    p.door("w.hall", "w.living", -3.2)
    p.door("w.hall", "w.bed1", 0.0)
    p.door("w.hall", "w.bed2", -3.95)
    p.door("w.hall", "w.bath", -2.075)
    p.door("e.hall", "e.living", 3.2)
    p.door("e.hall", "e.bed", 0.6)
    p.door("e.hall", "e.bath", 3.2)
    p.enter("stairs", 0.0)


# a wine lodge: its press room and its store
def adega(p):
    A, B, h = p.A, p.B, PARTITION / 2
    p.room("lagar", (-A, -B, -1.4 - h, B), "press")
    p.room("armazem", (-1.4 + h, -B, A, B), "store")
    p.door("lagar", "armazem", 0.0)
    p.enter("armazem", 2.0)


# a sugar mill: the mill, the boilers under the stack and the store
def engenho(p):
    A, B, h = p.A, p.B, PARTITION / 2
    p.room("moenda", (-A, -B, -1.85 - h, B), "mill")
    p.room("caldeiras", (-1.85 + h, -B, 1.95 - h, B), "boilers")
    p.room("armazem", (1.95 + h, -B, A, B), "store")
    p.door("moenda", "caldeiras", 0.5)
    p.door("caldeiras", "armazem", 0.5)
    p.enter("caldeiras", 0.0)


# a lighthouse keeper's house: a kitchen and two bedrooms off it
def keeper(p):
    elementar(p)


def houses():
    house("casa-elementar", 8.0, 6.0, 1, elementar, foot=OXIDE, smokes="kitchen", seed=11)
    house("casa-pescador", 7.0, 5.2, 1, pescador, kind="gable", roof=OLD_ROOF, shutters=WHITE,
          door=OXBLOOD, foot=ROYAL, seed=12)
    house("casa-alpendre", 9.0, 6.0, 1, alpendre, roof=OLD_ROOF, door=OXBLOOD,
          smokes="kitchen", seed=13, more=porch)
    house("casa-sobrado", 9.0, 7.0, 2, sobrado, storey=2.8, thick=0.4, smokes="e.back",
          seed=14)
    house("venda", 9.0, 7.0, 2, venda, storey=2.8, thick=0.4, roof=NEW_ROOF, shop=True,
          door=OXBLOOD, seed=15)
    house("quinta", 11.0, 9.0, 2, quinta, thick=0.5, balconies=True, pilaster=0.14, seed=16,
          more=lookout())
    house("moradia", 9.0, 11.0, 3, moradia, kind="gable", across=True, thick=0.4,
          balconies=True, pilaster=0.14, seed=17)
    house("predio", 7.0, 12.0, 3, predio, across=True, thick=0.4, shop=True, balconies=True,
          roof=OLD_ROOF, pilaster=0.16, seed=18)
    house("casa-moderna", 10.0, 8.0, 2, moderna, thick=0.3, roof=NEW_ROOF, plain=True,
          door=DARK_TIMBER, seed=19)
    house("bloco", 20.0, 11.0, 3, bloco, kind="flat", thick=0.3, plain=True, balconies=True,
          door=DARK_TIMBER, seed=20)
    house("adega", 12.0, 7.0, 1, adega, WHITE, kind="gable", barn=True, storey=2.8, thick=0.5,
          door=DARK_TIMBER, roof=OLD_ROOF, pilaster=0.2, seed=21)
    house("engenho", 12.0, 7.0, 1, engenho, CREAM, kind="gable", barn=True, storey=3.3,
          thick=0.5, door=OXBLOOD, pilaster=0.2, seed=22, more=stack)
    santana()
    palheiro()
    igreja()
    forte()
    farol()


# the metres a side a picture of leaves is laid at, and across and up one of bark: more than
# the longest face clad in either
LEAF_SPAN = 4.2
BARK_SPAN = (1.5, 13)


# a round limb from one point to another, its radius foot at the first and tip at the second
def limb(a, b, foot, tip, mat, sides=5):
    way = Vector(b) - Vector(a)
    bpy.ops.mesh.primitive_cone_add(vertices=sides, radius1=foot, radius2=tip,
                                    depth=way.length, location=(Vector(a) + Vector(b)) / 2)
    o = done(mat)
    o.rotation_euler = Vector((0, 0, 1)).rotation_difference(way.normalized()).to_euler()
    bpy.ops.object.shade_smooth()
    return o


# objects grown into one: the skin round them all, nothing of one left inside another, made
# of faces about a twentieth of across wide and folded to keep triangles. A wood is thousands
# of trees, and a frame's cost goes with their triangles
def together(objects, across, keep=110):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    o = bpy.context.active_object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    skin = o.modifiers.new("skin", "REMESH")
    skin.mode = "VOXEL"
    skin.voxel_size = across / 20
    bpy.ops.object.modifier_apply(modifier=skin.name)
    fewer = o.modifiers.new("fewer", "DECIMATE")
    fewer.ratio = min(1.0, keep / sum(len(p.vertices) - 2 for p in o.data.polygons))
    bpy.ops.object.modifier_apply(modifier=fewer.name)
    bpy.ops.object.shade_smooth()
    return o


# o painted as from a dome over it: the middle of its image on its top, the image's rim under
# its foot, every point of it painted once, so its faces share their points
def domed(o):
    mesh = o.data
    layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    low = [min(v.co[k] for v in mesh.vertices) for k in range(3)]
    high = [max(v.co[k] for v in mesh.vertices) for k in range(3)]
    mid = Vector([(a + b) / 2 for a, b in zip(low, high)])
    for poly in mesh.polygons:
        for loop in poly.loop_indices:
            d = (mesh.vertices[mesh.loops[loop].vertex_index].co - mid).normalized()
            r = 0.49 * math.sqrt(max(1 - d.z, 0) / 2) / (math.hypot(d.x, d.y) or 1)
            layer.data[loop].uv = (0.5 + r * d.x, 0.5 + r * d.y)
    return o


# o painted from above, its image wide across about its upright
def capped(o, wide):
    mesh = o.data
    layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for loop in poly.loop_indices:
            at = mesh.vertices[mesh.loops[loop].vertex_index].co
            layer.data[loop].uv = (0.5 + 0.49 * at.x / wide, 0.5 + 0.49 * at.y / wide)
    return o


def shade(rgb, k):
    return tuple(min(int(c * k), 255) for c in rgb)


def between(a, b):
    return tuple((x + y) // 2 for x, y in zip(a, b))


# how a tree's leaves are drawn: their kind, how long one is of its picture's side, how many
# a bough's end holds, how far its twigs fan (none a rosette) and by how many degrees its
# boughs' ends lift off the crown; a tree not named here bears needles
LEAVES = {
    "til": ("oval", 0.38, 11, 1, (28, 52)),
    "laurel": ("oval", 0.42, 10, 1, (28, 52)),
    "vinhatico": ("lance", 0.48, 12, 1, (28, 52)),
    "barbusano": ("oval", 0.36, 12, 1, (28, 52)),
    "faia": ("lance", 0.4, 13, 1, (28, 52)),
    "chestnut": ("lance", 0.52, 10, 1, (28, 52)),
    "acacia": ("oval", 0.22, 24, 1, (28, 52)),
    "vine": ("lobed", 0.44, 9, 1, (28, 52)),
    "eucalyptus": ("lance", 0.5, 11, 1, (5, 30)),
    "dragon-tree": ("lance", 0.8, 13, 0.05, (58, 76)),
}


# grown is a tree in the making: its parts given in crown widths off its foot, laid in metres
# for a crown as wide as crown, painted in its crown's colour, its lit leaves', its trunk's and
# what it bears, blossom or fruit; its boughs' ends stand out of its crown as cards
class grown:
    def __init__(self, name, crown, colours, seed):
        clear()
        dark, lit, trunk, bears = colours
        self.name, self.c, self.seed = name, crown, seed
        self.clumps, self.balls, self.cards = [], [], []
        # a clump alone is not grown into a skin: it is made of few faces as it is
        self.sparse = False
        # how many boughs' ends a clump holds
        self.each = 3
        # its crown's colour in most of its leaves, the lit ones among them
        mid = between(lit, dark)
        greens = [shade(dark, 1.1), shade(dark, 1.3), mid, mid, lit]
        kind, long, count, fan, self.lift = LEAVES.get(name, ("needle", 0.2, 0, 1, (28, 52)))
        # matt, all: a wood gleams nowhere. Its crown is painted from one picture laid over
        # it as a dome and its limbs are of one colour, so their faces share their points: a
        # wood is thousands of trees, and a frame's cost goes with their points
        self.leaf = pictured("leaf", foliage(greens, shade(dark, 0.8), n=256, kind=kind,
                                             long=min(long, 0.5) * 0.7 / crown, seed=seed,
                                             bears=bears), rough=1.0, blended=True)
        self.bark = paint("bark", trunk, rough=1.0)
        if name == "palm":
            ends = pinnate(greens, trunk, seed=seed)
        elif name == "banana":
            ends = blade(greens, shade(lit, 1.2), seed=seed)
        elif kind == "needle":
            ends = bough(greens, trunk, seed=seed, bears=bears)
        else:
            ends = spray(greens, trunk, leaves=count, kind=kind, long=long, seed=seed,
                         bears=bears, fan=fan)
        self.ends = pictured("ends", ends, cut=True, rough=1.0, blended=True)

    def at(self, p):
        return (p[0] * self.c, p[1] * self.c, p[2] * self.c)

    def limb(self, a, b, wide, tip):
        limb(self.at(a), self.at(b), wide * self.c / 2, tip * self.c / 2, self.bark)

    # a clump of leaves r round across and half as high as half says, at (x, y) off the trunk
    # and z up
    def tuft(self, x, y, z, r, half):
        self.seed += 1
        o = ball(self.at((x, y, z)), r * self.c, self.leaf, squash=(1, 1, half / r),
                 detail=1 if self.sparse else 2)
        rough(o, 0.1 * r * self.c, self.seed)
        self.clumps.append(o)
        self.balls.append((*self.at((x, y, z)), r * self.c, half * self.c))

    def clump(self, x, y, z, r):
        self.tuft(x, y, z, r, r)

    # a tier of boughs, a cone half wide to either side at base, its tip up at tip, every other
    # point of its hem drawn in and up: boughs, not a cone; boughs lie down it all round and
    # hang past its hem unless it is the tree's tip
    def tier(self, base, tip, half, turn, tipped=False):
        tall = (tip - base) * self.c
        wide = half * self.c
        o = post(0, 0, base * self.c, tip * self.c, wide * 0.85, 0.02, self.leaf, sides=8)
        o.rotation_euler = (0, 0, turn)
        for v in o.data.vertices:
            if v.co.z < 0 and v.index % 2 == 0:
                v.co.x *= 0.72
                v.co.y *= 0.72
                v.co.z += 0.22 * tall
        bpy.ops.object.shade_smooth()
        capped(o, wide)
        toned(o, lambda p, n: 0.5 + 0.4 * math.hypot(p.x, p.y) / wide + 0.2 * (p.z / tall
                                                                              + 0.5))
        if tipped:
            return
        slope = math.hypot(wide, tall)
        for j in range(5):
            a = 2 * math.pi * j / 5 + turn
            out = unit((math.cos(a) * tall, math.sin(a) * tall, wide))
            down = unit((math.cos(a) * wide, math.sin(a) * wide, -tall * 0.55))
            foot = (math.cos(a) * wide * 0.3, math.sin(a) * wide * 0.3,
                    base * self.c + tall * 0.6)
            self.cards.append((foot, down, out, 1.5 * wide + 0.3, 0.62 * slope + 0.2))

    # a long leaf arching from one point to another, wide across its middle: rising first,
    # then hanging to its end
    def frond(self, a, b, wide):
        a, b = Vector(self.at(a)), Vector(self.at(b))
        way = b - a
        mid = a + way * 0.55 + Vector((0, 0, 0.14 * way.length))
        end = b - Vector((0, 0, 0.12 * way.length))
        up = (0, 0, 1)
        self.cards.append((tuple(a), tuple((mid - a).normalized()), up, wide * self.c,
                           (mid - a).length, (0, 0.5)))
        self.cards.append((tuple(mid), tuple((end - mid).normalized()), up, wide * self.c,
                           (end - mid).length, (0.5, 1)))

    # its clumps grown into one crown, darker under and inside than over and outside, its
    # boughs' ends standing out of it; all of it held within its crown's width
    def done(self):
        if self.clumps:
            o = self.clumps[0]
            if len(self.clumps) > 1:
                o = together(self.clumps, self.c)
            else:
                bpy.context.view_layer.objects.active = o
                o.select_set(True)
                bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            domed(o)
            low = min(v.co.z for v in o.data.vertices)
            tall = max(v.co.z for v in o.data.vertices) - low
            toned(o, lambda p, n: 0.6 + 0.24 * (p.z - low) / tall + 0.2 * max(n.z, 0))
        if not self.sparse:
            self.cards += sprayed(self.balls, self.each, 0.32 * self.c, 0.32 * self.c,
                                  self.seed, self.lift)
        if self.cards:
            low = min(c[0][2] for c in self.cards)
            tall = max(c[0][2] for c in self.cards) - low or 1
            carded("ends", self.cards, self.ends, lambda p: 0.72 + 0.28 * (p[2] - low) / tall)
        held(self.c)
        export(self.name)


# a tree of a round crown in clumps on a trunk forking under it
def broadleaf(name, height, crown, colours, seed):
    top = height / crown
    t = grown(name, crown, colours, seed)
    t.limb((0, 0, 0), (0, 0, top - 0.8), 0.15, 0.09)
    t.limb((0, 0, top - 1), (-0.2, 0.08, top - 0.7), 0.06, 0.04)
    t.limb((0, 0, top - 1), (0.2, -0.08, top - 0.7), 0.06, 0.04)
    # four clumps round the trunk under three round it higher, one over them all
    for x, y in ((-0.19, -0.19), (0.19, -0.19), (0.19, 0.19), (-0.19, 0.19)):
        t.clump(x, y, top - 0.66, 0.24)
    for x, y in ((0, -0.2), (0.18, 0.1), (-0.18, 0.1)):
        t.clump(x, y, top - 0.42, 0.27)
    t.clump(0, 0, top - 0.28, 0.28)
    t.done()


# a tree of boughs in tiers narrowing to its top, each hanging over the one under it
def conifer(name, height, crown, colours, seed):
    top = height / crown
    foot = top * 0.12
    tiers = min(max(int(top * 2), 3), 7)
    rise = (top - foot) / tiers
    t = grown(name, crown, colours, seed)
    t.limb((0, 0, 0), (0, 0, top - 0.05), 0.1, 0.02)
    for k in range(tiers):
        base = foot + rise * k
        t.tier(base, min(base + rise * 1.3, top), 0.5 * (1 - k / tiers), k * 0.5,
               tipped=k == tiers - 1)
    t.done()


# a low thing of three stems, wider than tall
def shrub(name, height, crown, colours, seed):
    top = height / crown
    t = grown(name, crown, colours, seed)
    t.limb((-0.07, 0, 0), (-0.21, -0.04, top * 0.4), 0.05, 0.04)
    t.limb((0, 0.03, 0), (0, 0.05, top * 0.45), 0.05, 0.04)
    t.limb((0.07, 0, 0), (0.21, 0.04, top * 0.4), 0.05, 0.04)
    # a low bush's clumps are smaller, so its top one stays under its height
    k = min(top / 0.9, 1)
    t.clump(-0.29, -0.05, top * 0.38, 0.2 * k)
    t.clump(0.29, 0.05, top * 0.38, 0.2 * k)
    t.clump(0.13, -0.15, top * 0.5, 0.24 * k)
    t.clump(-0.13, 0.15, top * 0.5, 0.25 * k)
    t.clump(0, 0, top * 0.7, 0.26 * k)
    t.done()


# a tall tree, a long pale trunk under a narrow crown in loose tufts, a pair a storey down its
# trunk, each storey turned a quarter off the one over it
def slender(name, height, crown, colours, seed):
    top = height / crown
    t = grown(name, crown, colours, seed)
    t.limb((0, 0, 0), (0, 0, top - 0.4), 0.13, 0.06)
    for k in range(4):
        z = top - 0.38 - k * 0.33
        x, y = 0.18 * math.cos(k * QUARTER), 0.18 * math.sin(k * QUARTER)
        t.clump(x, y, z - 0.05, 0.2)
        t.clump(-x, -y, z + 0.05, 0.22)
    t.clump(0, 0, top - 0.2, 0.19)
    t.done()


# a tree of a thick bare trunk forking under a flat crown of tufts
def umbrella(name, height, crown, colours, seed):
    top = height / crown
    fork = top * 0.34
    t = grown(name, crown, colours, seed)
    t.limb((0, 0, 0), (0, 0, fork), 0.22, 0.16)
    for k in range(4):
        a = k * QUARTER + QUARTER / 2
        t.limb((0, 0, fork - 0.04), (0.26 * math.cos(a), 0.26 * math.sin(a), top - 0.3), 0.11,
               0.07)
    # its tufts in a dome, each flatter than round
    for k in range(6):
        a = k * math.pi / 3
        t.tuft(0.3 * math.cos(a), 0.3 * math.sin(a), top - 0.24, 0.17, 0.1)
    t.tuft(0, 0, top - 0.14, 0.2, 0.1)
    t.done()


# a plant of long leaves arching out of the top of its stem, the stem the share stem of its
# height, each leaf broad crown widths broad
def fronded(name, height, crown, stem, broad, colours, seed):
    top = height / crown
    low = top * stem
    t = grown(name, crown, colours, seed)
    t.sparse = True
    t.limb((0, 0, 0), (0, 0, low), 0.12, 0.09)
    # its leaves stand out all round, every other one higher, none past its crown's width
    reach = min(top - low, 0.5)
    out = 0.48 - broad
    for k in range(8):
        a = k * math.pi / 4
        up = reach * (0.72 if k % 2 == 0 else 0.3)
        t.frond((0, 0, low), (out * math.cos(a), out * math.sin(a), low + up), 2 * broad)
    t.clump(0, 0, low + min(reach * 0.6, top - low - 0.1), 0.1)
    t.done()


# the island's trees: each its crown's colour, its lit leaves', its trunk's and what it bears
def trees():
    broadleaf("til", 10, 6.5, ((22, 70, 38), (50, 104, 52), (62, 48, 36), None), 31)
    broadleaf("laurel", 7, 5.5, ((30, 84, 42), (64, 122, 58), (72, 54, 38), (226, 218, 150)),
              32)
    broadleaf("vinhatico", 9, 6, ((44, 96, 48), (150, 96, 60), (96, 64, 44), None), 33)
    broadleaf("barbusano", 8, 5.5, ((40, 76, 36), (86, 112, 48), (58, 46, 38), None), 34)
    broadleaf("faia", 6, 5, ((66, 110, 46), (112, 150, 64), (90, 74, 56), (128, 44, 62)), 35)
    broadleaf("chestnut", 9, 6.5, ((58, 112, 44), (132, 160, 62), (84, 62, 44),
                                   (198, 206, 104)), 36)
    broadleaf("acacia", 7, 5, ((70, 104, 62), (214, 190, 70), (70, 58, 48), None), 37)
    shrub("heather", 4, 4.5, ((98, 112, 62), (156, 160, 100), (92, 72, 52), (232, 220, 226)),
          38)
    shrub("vine", 1.8, 2.5, ((96, 132, 52), (148, 172, 70), (86, 66, 48), (96, 62, 124)), 39)
    conifer("pine", 10, 3.75, ((38, 90, 70), (54, 108, 82), (84, 58, 40), (124, 88, 56)), 40)
    conifer("cedar", 8, 5, ((44, 82, 84), (86, 124, 122), (104, 72, 56), None), 41)
    slender("eucalyptus", 12, 5, ((84, 116, 96), (134, 158, 136), (196, 184, 164), None), 42)
    umbrella("dragon-tree", 5.5, 6, ((62, 98, 66), (110, 140, 92), (150, 132, 112),
                                     (222, 132, 52)), 43)
    fronded("palm", 8, 5, 0.6, 0.08, ((52, 110, 48), (98, 150, 60), (120, 92, 64),
                                      (224, 150, 52)), 44)
    fronded("banana", 3, 3.5, 0.25, 0.16, ((72, 136, 50), (136, 180, 66), (112, 124, 62),
                                           (226, 208, 84)), 45)


for make in (walker, rival, porter, traveller, cart, lamp, pier, deck, chapel, houses, trees):
    make()
