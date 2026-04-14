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
    elif hasattr(self, "script_file"):  
        for project in prefs.projects:
            for rule in project.rules:
                if rule.as_pointer() == self.as_pointer():
                    core.save_config(context, project)
                    return

def trigger_load(self, context):
    """Callback to load rules immediately when scripts path is changed"""
    if core._is_loading_config:
        return
    if hasattr(self, "rules"):
        core.load_config(context, self)

def auto_detect_scripts_path(self, context):
    """Callback when project_root changes. Sets scripts path based on Kitsu match."""
    if core._is_loading_config:
        return
        
    if self.project_root:
        is_kitsu = False
        
        if hasattr(core, "get_kitsu_project_root"):
            kitsu_root = core.get_kitsu_project_root(context)
            if kitsu_root:
                try:
                    abs_current = os.path.normcase(os.path.abspath(bpy.path.abspath(self.project_root)))
                    abs_kitsu = os.path.normcase(os.path.abspath(bpy.path.abspath(kitsu_root)))
                    is_kitsu = (abs_current == abs_kitsu)
                except (AttributeError, ValueError, OSError):
                    pass
                
        if is_kitsu:
            self.scripts_rel_path = "svn/tools/automaton"
        else:
            self.scripts_rel_path = "automaton"
            
    trigger_load(self, context)

def get_available_scripts(self, context):
    """Callback to populate the EnumProperty with scripts and directories from the resolved path."""
    # Tuples contain: (identifier, name, description, icon, unique_number)
    # Blender strictly requires ALL items in a dynamic enum to have the exact same tuple length.
    items = [("NONE", "None", "No script or directory selected", 'NONE', 0)]
    try:
        addon = context.preferences.addons.get(__package__)
        if not addon:
            return items
        prefs = addon.preferences
        
        scripts_dir = None
        for project in prefs.projects:
            for rule in project.rules:
                if rule.as_pointer() == self.as_pointer():
                    scripts_dir = core.get_scripts_dir(project)
                    break
            if scripts_dir:
                break
                
        if scripts_dir and os.path.isdir(scripts_dir):
            py_files, py_dirs = core.get_cached_items(scripts_dir)
            
            idx = 1
            for i, d in enumerate(sorted(py_dirs)):
                
                # Insert a visual separator line between groups
                if i > 0:
                    # Identifiers MUST be unique.
                    items.append((f"__SEP_{idx}__", "", "", 'NONE', idx))
                    idx += 1
                
                if d == '.':
                    items.append(('./', "All Scripts", "Run all scripts in the script directory", 'FILE_FOLDER', idx))
                    idx += 1
                    for f in sorted(py_files):
                        if '/' not in f:
                            items.append((f, os.path.splitext(f)[0], "Run this script", 'FILE_SCRIPT', idx))
                            idx += 1
                else:
                    items.append((d + '/', d, f"Run all scripts in the {d} directory", 'FILE_FOLDER', idx))
                    idx += 1
                    prefix = d + '/'
                    for f in sorted(py_files):
                        if f.startswith(prefix) and '/' not in f[len(prefix):]:
                            name = os.path.splitext(os.path.basename(f))[0]
                            items.append((f, f"{d} - {name}", "Run this script", 'FILE_SCRIPT', idx))
                            idx += 1
    except (AttributeError, TypeError, ValueError, OSError):
        pass
        
    return items

# ------------------------------------------------------------------------
#    Property Groups
# ------------------------------------------------------------------------

SCOPE_HELP_STRING = (
    "Directory Wildcard Syntax:\n"
    "  * = Matches any directories/characters (e.g., '*/characters/*')\n"
    "  ? = Matches any single character (e.g., 'shot_0?/')\n"
    "  // = Starts match strictly from Project Root (e.g., '//assets/')\n"
    "Auto-Wildcards:\n"
    "  'chars' becomes '*chars*'\n"
    "  '//assets' becomes '//assets/*'\n"
    "Separate multiple paths with commas."
)

FILE_HELP_STRING = (
    "File Wildcard Syntax:\n"
    "  * = Matches any characters (e.g., '*_rig.blend')\n"
    "  ? = Matches any single character (e.g., 'shot_0?.blend')\n"
    "Auto-Wildcards:\n"
    "  'rig' becomes '*rig*'\n"
    "Separate multiple filenames with commas."
)

class AutomatonRule(bpy.types.PropertyGroup):
    script_file: bpy.props.EnumProperty(
        name="Target",
        items=get_available_scripts,
        update=trigger_save
    )
    handler_type: bpy.props.EnumProperty(
        name="Trigger",
        items=[
            ('none', "None (Manual Only)", "Never triggers automatically, only shows in the N-panel for manual execution"),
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
        default='none',
        update=trigger_save
    )
    blender_versions: bpy.props.StringProperty(
        name="Blender Versions",
        description="List of Blender versions to target. Separate multiple versions with commas (e.g., '4.2, 5.1.1'). Leave empty to run on all versions",
        default="",
        update=trigger_save
    )
    dir_scope_include: bpy.props.StringProperty(
        name="Directory Scope (Include)",
        description=f"Only run if the blend file exists inside these directories.\n\n{SCOPE_HELP_STRING}",
        default="",
        update=trigger_save
    )
    dir_scope_exclude: bpy.props.StringProperty(
        name="Directory Scope (Exclude)",
        description=f"Skip running if the blend file exists inside these directories.\n\n{SCOPE_HELP_STRING}",
        default="",
        update=trigger_save
    )
    file_filter: bpy.props.StringProperty(
        name="Include Filters",
        description=f"Only run if the blend file name matches these conditions.\n\n{FILE_HELP_STRING}",
        default="",
        update=trigger_save
    )
    file_exclude: bpy.props.StringProperty(
        name="Exclude Filters",
        description=f"Skip running if the blend file name matches these conditions.\n\n{FILE_HELP_STRING}",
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
    once_per_session: bpy.props.BoolProperty(
        name="Once Per Session",
        description="Runs only once until Blender is restarted",
        default=False,
        update=trigger_save
    )
    enabled: bpy.props.BoolProperty(
        name="Enabled",
        default=True,
        update=trigger_save
    )

class AutomatonLocalOverride(bpy.types.PropertyGroup):
    rule_id: bpy.props.StringProperty()

class AutomatonProject(bpy.types.PropertyGroup):
    name: bpy.props.StringProperty(
        name="Project Name",
        description="Name of the project configuration",
        default="New Project",
        update=trigger_save
    )
    project_root: bpy.props.StringProperty(
        name="Project Root Directory",
        description="Choose the main absolute root directory of your project",
        default="",
        update=auto_detect_scripts_path
    )
    scripts_rel_path: bpy.props.StringProperty(
        name="Scripts Sub-path",
        description="Relative path from project root to the scripts directory",
        default="automaton",
        update=trigger_load
    )
    rules: bpy.props.CollectionProperty(type=AutomatonRule)
    active_rule_index: bpy.props.IntProperty()
    
    expanded: bpy.props.BoolProperty(
        name="Expanded",
        default=True
    )

classes = (
    AutomatonRule,
    AutomatonLocalOverride,
    AutomatonProject,
)