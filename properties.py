import bpy
import os
from . import core

# ------------------------------------------------------------------------
#    Properties & Data Callbacks
# ------------------------------------------------------------------------

def trigger_save(self, context):
    """Callback to trigger auto-saving when a user edits a property in the UI"""
    if core._is_loading_config:
        return
        
    addon = context.preferences.addons.get(__package__)
    if not addon: 
        return
    prefs = addon.preferences
    
    if hasattr(self, "rules") and hasattr(self, "project_root"):  
        core.save_config(context, self)
    elif hasattr(self, "rules") and hasattr(self, "rel_path"): 
        for folder in prefs.folders:
            for sp in folder.subpaths:
                if sp.as_pointer() == self.as_pointer():
                    core.save_config(context, folder)
                    return
    elif hasattr(self, "script_file") or hasattr(self, "is_inherited"):  
        for rule in prefs.general_rules:
            if rule.as_pointer() == self.as_pointer():
                core.save_general_config(context, prefs)
                return
        for folder in prefs.folders:
            for rule in folder.rules:
                if rule.as_pointer() == self.as_pointer():
                    core.save_config(context, folder)
                    return
            for sp in folder.subpaths:
                for rule in sp.rules:
                    if rule.as_pointer() == self.as_pointer():
                        core.save_config(context, folder)
                        return
                for rule in sp.inherited_rules:
                    if rule.as_pointer() == self.as_pointer():
                        core.save_config(context, folder)
                        return

def trigger_load(self, context):
    """Callback to load rules immediately when a path is changed"""
    if core._is_loading_config:
        return
    if hasattr(self, "rules"):
        core.load_config(context, self)

def trigger_load_general(self, context):
    """Callback to load rules for the global configuration"""
    if core._is_loading_config:
        return
    core.load_general_config(context, self)

def auto_detect_scripts_path(self, context):
    """Callback when project_root changes. Sets scripts path based on Kitsu match."""
    if core._is_loading_config:
        return
        
    if self.project_root:
        kitsu_root = core.get_kitsu_project_root(context)
        is_kitsu = False
        
        if kitsu_root:
            try:
                abs_current = os.path.normcase(os.path.abspath(bpy.path.abspath(self.project_root)))
                abs_kitsu = os.path.normcase(os.path.abspath(bpy.path.abspath(kitsu_root)))
                is_kitsu = (abs_current == abs_kitsu)
            except Exception:
                pass
                
        if is_kitsu:
            self.scripts_rel_path = "svn/tools/automaton"
        else:
            self.scripts_rel_path = "automaton"
            
    trigger_load(self, context)

def get_available_scripts(self, context):
    """Callback to populate the EnumProperty with scripts from the resolved directory."""
    items = [("NONE", "None", "No script selected")]
    try:
        addon = context.preferences.addons.get(__package__)
        if not addon:
            return items
        prefs = addon.preferences
        scripts_dir = None
        
        for rule in prefs.general_rules:
            if rule.as_pointer() == self.as_pointer():
                if prefs.general_scripts_path:
                    scripts_dir = bpy.path.abspath(prefs.general_scripts_path)
                break
                
        if not scripts_dir:
            for folder in prefs.folders:
                for rule in folder.rules:
                    if rule.as_pointer() == self.as_pointer():
                        scripts_dir = core.get_scripts_dir(folder)
                        break
                if not scripts_dir:
                    for sp in folder.subpaths:
                        for rule in sp.rules:
                            if rule.as_pointer() == self.as_pointer():
                                scripts_dir = core.get_scripts_dir(folder)
                                break
                        if scripts_dir: break
                if scripts_dir:
                    break
                
        if scripts_dir and os.path.isdir(scripts_dir):
            py_files = [f for f in os.listdir(scripts_dir) if f.endswith('.py')]
            for f in sorted(py_files):
                items.append((f, os.path.splitext(f)[0], ""))
                
        return items
    except Exception:
        return items


# ------------------------------------------------------------------------
#    Property Groups
# ------------------------------------------------------------------------

class AutomatonRule(bpy.types.PropertyGroup):
    script_file: bpy.props.EnumProperty(
        name="Script",
        items=get_available_scripts,
        update=trigger_save
    )
    handler_type: bpy.props.EnumProperty(
        name="Event",
        items=[
            ('animation_playback_pre', "Before Animation Playback", "Run before starting animation playback"),
            ('animation_playback_post', "After Animation Playback", "Run after ending animation playback"),
            ('blend_import_pre', "Before Blend Import", "Run before linking or appending data"),
            ('blend_import_post', "After Blend Import", "Run after linking or appending data"),
            ('composite_pre', "Before Composite", "Run before compositing background job"),
            ('composite_post', "After Composite", "Run after compositing background job"),
            ('composite_cancel', "On Composite Cancel", "Run on canceling a compositing background job"),
            ('depsgraph_update_pre', "Before Depsgraph Update", "Run before scene data updates"),
            ('depsgraph_update_post', "After Depsgraph Update", "Run after scene data updates"),
            ('frame_change_pre', "Before Frame Change", "Run before frame change"),
            ('frame_change_post', "After Frame Change", "Run after frame change"),
            ('load_pre', "Before File Load", "Run before loading a new blend file"),
            ('load_post', "After File Load", "Run after loading a blend file"),
            ('object_bake_pre', "Before Object Bake", "Run before starting a bake job"),
            ('object_bake_complete', "After Object Bake", "Run after completing a bake job"),
            ('object_bake_cancel', "On Object Bake Cancel", "Run on canceling a bake job"),
            ('redo_pre', "Before Redo", "Run before loading a redo step"),
            ('redo_post', "After Redo", "Run after loading a redo step"),
            ('render_init', "On Render Init", "Run on initialization of a render job"),
            ('render_pre', "Before Render", "Run before rendering starts"),
            ('render_post', "After Render", "Run after rendering finishes"),
            ('render_write', "On Render Write", "Run after a render frame is written"),
            ('render_complete', "On Render Complete", "Run on completion of render job"),
            ('render_cancel', "On Render Cancel", "Run on canceling a render job"),
            ('save_pre', "Before Save", "Run before saving"),
            ('save_post', "After Save", "Run after saving"),
            ('undo_pre', "Before Undo", "Run before loading an undo step"),
            ('undo_post', "After Undo", "Run after loading an undo step"),
        ],
        update=trigger_save
    )
    file_filter: bpy.props.StringProperty(
        name="Include Filters",
        description="Only run if the blend file name matches these patterns (e.g., *rig.blend, char_*). Separate multiple with commas. Leave empty to run in all files.",
        default="",
        update=trigger_save
    )
    file_exclude: bpy.props.StringProperty(
        name="Exclude Filters",
        description="Skip running if the blend file name matches these patterns (e.g., *temp.blend, backup_*). Separate multiple with commas. Leave empty to never skip.",
        default="",
        update=trigger_save
    )
    cooldown_hours: bpy.props.FloatProperty(
        name="Cooldown (Hours)",
        description="Minimum time in hours between executions. 0.0 means it runs every time",
        default=0.0,
        min=0.0,
        update=trigger_save
    )
    run_in_projects: bpy.props.BoolProperty(
        name="Run in Projects",
        description="If enabled, this trigger will execute even when the current file belongs to a configured project",
        default=False,
        update=trigger_save
    )
    run_globally: bpy.props.BoolProperty(
        name="Run Globally",
        description="If enabled, this project trigger will execute on ALL files, even outside this project",
        default=False,
        update=trigger_save
    )
    enabled: bpy.props.BoolProperty(
        name="Enabled",
        default=True,
        update=trigger_save
    )

class AutomatonInheritedRule(bpy.types.PropertyGroup):
    script_file: bpy.props.StringProperty()
    handler_type: bpy.props.StringProperty()
    file_filter: bpy.props.StringProperty()
    file_exclude: bpy.props.StringProperty()
    cooldown_hours: bpy.props.FloatProperty()
    run_in_projects: bpy.props.BoolProperty(default=False)
    run_globally: bpy.props.BoolProperty(default=False)
    enabled: bpy.props.BoolProperty(name="Enabled", default=True, update=trigger_save)
    is_inherited: bpy.props.BoolProperty(default=True)

class AutomatonDisabledRule(bpy.types.PropertyGroup):
    rule_id: bpy.props.StringProperty()

class AutomatonLocalOverride(bpy.types.PropertyGroup):
    trigger_id: bpy.props.StringProperty()

class AutomatonSubpath(bpy.types.PropertyGroup):
    rel_path: bpy.props.StringProperty(
        name="Relative Subpath",
        description="Relative path from project root to apply specific triggers (e.g. assets/characters)",
        default="",
        update=trigger_save
    )
    rules: bpy.props.CollectionProperty(type=AutomatonRule)
    active_rule_index: bpy.props.IntProperty()
    
    inherited_rules: bpy.props.CollectionProperty(type=AutomatonInheritedRule)
    active_inherited_index: bpy.props.IntProperty()
    
    disabled_project_rules: bpy.props.CollectionProperty(type=AutomatonDisabledRule)
    expanded: bpy.props.BoolProperty(
        name="Expanded",
        default=True
    )

class AutomatonFolder(bpy.types.PropertyGroup):
    name: bpy.props.StringProperty(
        name="Project Name",
        description="Name of the project configuration",
        default="New Project",
        update=trigger_save
    )
    project_root: bpy.props.StringProperty(
        name="Project Root Directory",
        description="Choose the main root directory of your project",
        default="",
        update=auto_detect_scripts_path
    )
    scripts_rel_path: bpy.props.StringProperty(
        name="Scripts Sub-path",
        description="Relative path from project root to the scripts folder",
        default="automaton",
        update=trigger_load
    )
    rules: bpy.props.CollectionProperty(type=AutomatonRule)
    active_rule_index: bpy.props.IntProperty()
    
    subpaths: bpy.props.CollectionProperty(type=AutomatonSubpath)
    active_subpath_index: bpy.props.IntProperty()
    
    expanded: bpy.props.BoolProperty(
        name="Expanded",
        default=True
    )

classes = (
    AutomatonRule,
    AutomatonInheritedRule,
    AutomatonDisabledRule,
    AutomatonLocalOverride,
    AutomatonSubpath,
    AutomatonFolder,
)