import bpy

# Multi-file reloading code
if "bpy" in locals():
    import importlib
    if "core" in locals():
        importlib.reload(core)
    if "ui" in locals():
        importlib.reload(ui)

from . import core
from . import ui

# ------------------------------------------------------------------------
#    App Handlers logic
# ------------------------------------------------------------------------

@bpy.app.handlers.persistent
def handler_animation_playback_pre(*args, **kwargs): core.run_automated_scripts('animation_playback_pre', "automaton")

@bpy.app.handlers.persistent
def handler_animation_playback_post(*args, **kwargs): core.run_automated_scripts('animation_playback_post', "automaton")

@bpy.app.handlers.persistent
def handler_blend_import_pre(*args, **kwargs): core.run_automated_scripts('blend_import_pre', "automaton")

@bpy.app.handlers.persistent
def handler_blend_import_post(*args, **kwargs): core.run_automated_scripts('blend_import_post', "automaton")

@bpy.app.handlers.persistent
def handler_composite_pre(*args, **kwargs): core.run_automated_scripts('composite_pre', "automaton")

@bpy.app.handlers.persistent
def handler_composite_post(*args, **kwargs): core.run_automated_scripts('composite_post', "automaton")

@bpy.app.handlers.persistent
def handler_composite_cancel(*args, **kwargs): core.run_automated_scripts('composite_cancel', "automaton")

@bpy.app.handlers.persistent
def handler_depsgraph_update_pre(*args, **kwargs): core.run_automated_scripts('depsgraph_update_pre', "automaton")

@bpy.app.handlers.persistent
def handler_depsgraph_update_post(*args, **kwargs): core.run_automated_scripts('depsgraph_update_post', "automaton")

@bpy.app.handlers.persistent
def handler_frame_change_pre(*args, **kwargs): core.run_automated_scripts('frame_change_pre', "automaton")

@bpy.app.handlers.persistent
def handler_frame_change_post(*args, **kwargs): core.run_automated_scripts('frame_change_post', "automaton")

@bpy.app.handlers.persistent
def handler_load_pre(*args, **kwargs): core.run_automated_scripts('load_pre', "automaton")

@bpy.app.handlers.persistent
def handler_load_post(*args, **kwargs): core.run_automated_scripts('load_post', "automaton")

@bpy.app.handlers.persistent
def handler_object_bake_pre(*args, **kwargs): core.run_automated_scripts('object_bake_pre', "automaton")

@bpy.app.handlers.persistent
def handler_object_bake_complete(*args, **kwargs): core.run_automated_scripts('object_bake_complete', "automaton")

@bpy.app.handlers.persistent
def handler_object_bake_cancel(*args, **kwargs): core.run_automated_scripts('object_bake_cancel', "automaton")

@bpy.app.handlers.persistent
def handler_redo_pre(*args, **kwargs): core.run_automated_scripts('redo_pre', "automaton")

@bpy.app.handlers.persistent
def handler_redo_post(*args, **kwargs): core.run_automated_scripts('redo_post', "automaton")

@bpy.app.handlers.persistent
def handler_render_init(*args, **kwargs): core.run_automated_scripts('render_init', "automaton")

@bpy.app.handlers.persistent
def handler_render_pre(*args, **kwargs): core.run_automated_scripts('render_pre', "automaton")

@bpy.app.handlers.persistent
def handler_render_post(*args, **kwargs): core.run_automated_scripts('render_post', "automaton")

@bpy.app.handlers.persistent
def handler_render_write(*args, **kwargs): core.run_automated_scripts('render_write', "automaton")

@bpy.app.handlers.persistent
def handler_render_complete(*args, **kwargs): core.run_automated_scripts('render_complete', "automaton")

@bpy.app.handlers.persistent
def handler_render_cancel(*args, **kwargs): core.run_automated_scripts('render_cancel', "automaton")

@bpy.app.handlers.persistent
def handler_save_pre(*args, **kwargs): core.run_automated_scripts('save_pre', "automaton")

@bpy.app.handlers.persistent
def handler_save_post(*args, **kwargs): core.run_automated_scripts('save_post', "automaton")

@bpy.app.handlers.persistent
def handler_undo_pre(*args, **kwargs): core.run_automated_scripts('undo_pre', "automaton")

@bpy.app.handlers.persistent
def handler_undo_post(*args, **kwargs): core.run_automated_scripts('undo_post', "automaton")

HANDLER_DEFINITIONS = [
    ('animation_playback_pre', handler_animation_playback_pre),
    ('animation_playback_post', handler_animation_playback_post),
    ('blend_import_pre', handler_blend_import_pre),
    ('blend_import_post', handler_blend_import_post),
    ('composite_pre', handler_composite_pre),
    ('composite_post', handler_composite_post),
    ('composite_cancel', handler_composite_cancel),
    ('depsgraph_update_pre', handler_depsgraph_update_pre),
    ('depsgraph_update_post', handler_depsgraph_update_post),
    ('frame_change_pre', handler_frame_change_pre),
    ('frame_change_post', handler_frame_change_post),
    ('load_pre', handler_load_pre),
    ('load_post', handler_load_post),
    ('object_bake_pre', handler_object_bake_pre),
    ('object_bake_complete', handler_object_bake_complete),
    ('object_bake_cancel', handler_object_bake_cancel),
    ('redo_pre', handler_redo_pre),
    ('redo_post', handler_redo_post),
    ('render_init', handler_render_init),
    ('render_pre', handler_render_pre),
    ('render_post', handler_render_post),
    ('render_write', handler_render_write),
    ('render_complete', handler_render_complete),
    ('render_cancel', handler_render_cancel),
    ('save_pre', handler_save_pre),
    ('save_post', handler_save_post),
    ('undo_pre', handler_undo_pre),
    ('undo_post', handler_undo_post),
]

def register_handlers():
    for name, func in HANDLER_DEFINITIONS:
        handler_list = getattr(bpy.app.handlers, name, None)
        if handler_list is not None:
            handler_list.append(func)

def unregister_handlers():
    for name, func in HANDLER_DEFINITIONS:
        handler_list = getattr(bpy.app.handlers, name, None)
        if handler_list is not None and func in handler_list:
            handler_list.remove(func)


# ------------------------------------------------------------------------
#    Registration
# ------------------------------------------------------------------------

def sync_ui_with_configs():
    """Timer callback to sync the preferences UI with shared JSON configs on load."""
    prefs = bpy.context.preferences.addons.get("automaton")
    if prefs and hasattr(prefs, 'preferences'):
        addon_prefs = prefs.preferences
        
        if ui.AUTOMATON_PT_view3d_panel.bl_category != addon_prefs.panel_tab_name:
            ui.update_panel_category(addon_prefs, bpy.context)
        
        if len(addon_prefs.folders) == 0:
            kitsu_root = core.get_kitsu_project_root(bpy.context)
            if kitsu_root:
                folder = addon_prefs.folders.add()
                folder.project_root = kitsu_root
                
        for folder in addon_prefs.folders:
            core.load_config(bpy.context, folder)
            
        if addon_prefs.general_scripts_path:
            core.load_general_config(bpy.context, addon_prefs)
            
    return None

def register():
    for cls in ui.classes:
        bpy.utils.register_class(cls)
    
    bpy.types.Scene.automaton_disabled_triggers = bpy.props.CollectionProperty(type=ui.AutomatonLocalOverride)
    
    register_handlers()
    # Execute sync once shortly after addon loads
    bpy.app.timers.register(sync_ui_with_configs, first_interval=0.1)

def unregister():
    if bpy.app.timers.is_registered(sync_ui_with_configs):
        bpy.app.timers.unregister(sync_ui_with_configs)
    
    del bpy.types.Scene.automaton_disabled_triggers
    
    unregister_handlers()
    for cls in reversed(ui.classes):
        bpy.utils.unregister_class(cls)

if __name__ == "__main__":
    register()