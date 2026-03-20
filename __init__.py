import bpy

# Multi-file reloading code
if "bpy" in locals():
    import importlib
    if "core" in locals():
        importlib.reload(core)
    if "properties" in locals():
        importlib.reload(properties)
    if "operators" in locals():
        importlib.reload(operators)
    if "preferences" in locals():
        importlib.reload(preferences)
    if "panels" in locals():
        importlib.reload(panels)
    if "handlers" in locals():
        importlib.reload(handlers)

from . import core, properties, operators, preferences, panels, handlers
import addon_utils

# ------------------------------------------------------------------------
#    Status Bar / Footer
# ------------------------------------------------------------------------

_automaton_version = None

def get_addon_version():
    global _automaton_version
    if _automaton_version is None:
        _automaton_version = "Unknown"
        for mod in addon_utils.modules():
            if mod.__name__ == __package__:
                version_tuple = mod.bl_info.get("version")
                if version_tuple:
                    _automaton_version = ".".join(map(str, version_tuple))
                break
    return _automaton_version

def draw_statusbar(self, context):
    layout = self.layout
    layout.separator()
    layout.label(text=f"Automaton v{get_addon_version()}")

# ------------------------------------------------------------------------
#    Registration
# ------------------------------------------------------------------------

def sync_ui_with_configs():
    """Timer callback to sync the preferences UI with shared JSON configs on load."""
    prefs = bpy.context.preferences.addons.get(__package__)
    if prefs and hasattr(prefs, 'preferences'):
        addon_prefs = prefs.preferences
        
        if panels.AUTOMATON_PT_view3d_panel.bl_category != addon_prefs.panel_tab_name:
            preferences.update_panel_category(addon_prefs, bpy.context)
        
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
    # Register in strictly dependent order: Properties -> Operators -> Preferences -> Panels
    for cls in properties.classes:
        bpy.utils.register_class(cls)
    for cls in operators.classes:
        bpy.utils.register_class(cls)
    for cls in preferences.classes:
        bpy.utils.register_class(cls)
    for cls in panels.classes:
        bpy.utils.register_class(cls)
    
    # Add to Blender's footer (Status Bar)
    bpy.types.STATUSBAR_HT_header.append(draw_statusbar)
    
    # Needs to access properties instead of ui now
    bpy.types.Scene.automaton_disabled_triggers = bpy.props.CollectionProperty(type=properties.AutomatonLocalOverride)
    
    handlers.register_handlers()
    # Execute sync once shortly after addon loads
    bpy.app.timers.register(sync_ui_with_configs, first_interval=0.1)

def unregister():
    if bpy.app.timers.is_registered(sync_ui_with_configs):
        bpy.app.timers.unregister(sync_ui_with_configs)
    
    del bpy.types.Scene.automaton_disabled_triggers
    
    # Remove from Blender's footer (Status Bar)
    bpy.types.STATUSBAR_HT_header.remove(draw_statusbar)
    
    handlers.unregister_handlers()
    
    # Unregister in reverse order
    for cls in reversed(panels.classes):
        bpy.utils.unregister_class(cls)
    for cls in reversed(preferences.classes):
        bpy.utils.unregister_class(cls)
    for cls in reversed(operators.classes):
        bpy.utils.unregister_class(cls)
    for cls in reversed(properties.classes):
        bpy.utils.unregister_class(cls)

if __name__ == "__main__":
    register()