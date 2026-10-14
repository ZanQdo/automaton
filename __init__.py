import bpy

# Multi-file reloading code
if "bpy" in locals():
    import importlib
    if "core" in locals():
        importlib.reload(core)
        importlib.reload(properties)
        importlib.reload(operators)
        importlib.reload(preferences)
        importlib.reload(panels)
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
    layout.label(text=f"🤖 Automaton {get_addon_version()}")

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
        
        if addon_prefs.project_config:
            core.load_config(bpy.context, addon_prefs.project_config)
            
    return None

@bpy.app.handlers.persistent
def auto_load_project_config(dummy):
    """Loads the project config whenever a blend file is opened."""
    prefs = bpy.context.preferences.addons.get(__package__)
    if prefs and hasattr(prefs, 'preferences'):
        if prefs.preferences.project_config:
            from . import core
            core.load_config(bpy.context, prefs.preferences.project_config)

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
    
    bpy.types.Scene.automaton_disabled_rules = bpy.props.CollectionProperty(type=properties.AutomatonLocalOverride)
    
    handlers.register_handlers()
    core.register_core_timers()
    
    # Execute sync once shortly after addon loads
    bpy.app.timers.register(sync_ui_with_configs, first_interval=0.1)
    
    # Hook into file loading to update rules when opening different projects
    if auto_load_project_config not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(auto_load_project_config)

def unregister():
    if bpy.app.timers.is_registered(sync_ui_with_configs):
        bpy.app.timers.unregister(sync_ui_with_configs)
        
    if auto_load_project_config in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(auto_load_project_config)
        
    core.unregister_core_timers()
    
    del bpy.types.Scene.automaton_disabled_rules
    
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