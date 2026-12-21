"""Look round the 教学楼 interior in Blender (preview_interior.bat opens out/campus/campus_interior.blend with this).

The 3D view renders live with Cycles on the GPU. The sidebar (N key) has a tab "教学楼室内" with a button per
viewpoint; the buttons put the view where the matching photo or video frame was taken.
Walk: Shift + ` (the key left of 1), then W A S D, the mouse to look, Q / E down / up, Shift to run,
left click to stop where you are, right click to go back.
"""
import bpy
from mathutils import Vector

VIEWS = [('i_atrium', '中庭（向南看连廊、大屏）'), ('i_entry', '中庭（向北看正门、玻璃筒）'),
         ('i_down', '高层连廊往下看'), ('i_up', '高层往北看玻璃筒'),
         ('i_rear', '后厅（影壁、后门）'), ('i_corr', '二楼走廊'),
         ('i_back', '教室（看后墙）'), ('i_front', '教室（看讲台）'), ('i_desks', '教室（桌椅）'),
         ('i_stair', '楼梯')]


def view3d():
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                return win, area, area.spaces.active
    return None, None, None


def go(name):
    cam = bpy.data.objects.get('cam_' + name)
    win, area, sp = view3d()
    if not cam or not sp:
        return
    r3d = sp.region_3d
    r3d.view_perspective = 'PERSP'
    r3d.view_matrix = cam.matrix_world.inverted()
    r3d.view_distance = 3.0
    r3d.view_location = cam.matrix_world.translation + cam.matrix_world.to_3x3() @ Vector((0, 0, -3.0))
    sp.lens = cam.data.lens
    sp.clip_start = 0.05
    sp.clip_end = 800


class TIN_OT_view(bpy.types.Operator):
    bl_idname = 'tin.view'
    bl_label = 'Go'
    name: bpy.props.StringProperty()

    def execute(self, context):
        go(self.name)
        return {'FINISHED'}


class TIN_PT_views(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = '教学楼室内'
    bl_label = '视角'

    def draw(self, context):
        col = self.layout.column(align=True)
        for n, label in VIEWS:
            col.operator('tin.view', text=label).name = n
        self.layout.label(text='行走：Shift+` ，WASD，QE 上下')
        self.layout.prop(context.scene.view_settings, 'exposure', text='亮度')


def setup():
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        sc.cycles.device = 'GPU'
    except Exception as e:
        print('GPU setup failed:', e)
    sc.cycles.preview_samples = 64
    sc.cycles.use_preview_denoising = True
    sc.view_settings.exposure = 1.2                    # indoors is darker than the street the scene is set for
    win, area, sp = view3d()
    if sp:
        sp.shading.type = 'RENDERED'
        sp.overlay.show_overlays = False
        sp.show_region_ui = True
        go('i_atrium')
    return None


for c in (TIN_OT_view, TIN_PT_views):
    bpy.utils.register_class(c)
bpy.app.timers.register(setup, first_interval=1.5)
