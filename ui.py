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

def defer_panel_update():
    addon = bpy.context.preferences.addons.get(__package__)
    if not addon: return None
    prefs = addon.preferences
    
    try: bpy.utils.unregister_class(AUTOMATON_PT_view3d_panel)
    except: pass
    try: bpy.utils.unregister_class(AUTOMATON_PT_vse_panel)
    except: pass
    
    AUTOMATON_PT_view3d_panel.bl_category = prefs.panel_tab_name
    AUTOMATON_PT_vse_panel.bl_category = prefs.panel_tab_name
    
    try: bpy.utils.register_class(AUTOMATON_PT_view3d_panel)
    except: pass
    try: bpy.utils.register_class(AUTOMATON_PT_vse_panel)
    except: pass
    
    return None

def update_panel_category(self, context):
    if not bpy.app.timers.is_registered(defer_panel_update):
        bpy.app.timers.register(defer_panel_update, first_interval=0.01)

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
        name="Run In Files (optional)",
        description="Only run if the blend file name matches these patterns (e.g., *rig.blend, char_*). Separate multiple with commas. Leave empty to run in all files.",
        default="",
        update=trigger_save
    )
    file_exclude: bpy.props.StringProperty(
        name="Skip Files (optional)",
        description="Skip running if the blend file name matches these patterns (e.g., *temp.blend, backup_*). Separate multiple with commas. Leave empty to never skip.",
        default="",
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
    inherited_rules: bpy.props.CollectionProperty(type=AutomatonInheritedRule)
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
        subtype='DIR_PATH',
        update=auto_detect_scripts_path
    )
    scripts_rel_path: bpy.props.StringProperty(
        name="Scripts Sub-path",
        description="Relative path from project root to the scripts folder",
        default="automaton",
        update=trigger_load
    )
    rules: bpy.props.CollectionProperty(type=AutomatonRule)
    subpaths: bpy.props.CollectionProperty(type=AutomatonSubpath)
    expanded: bpy.props.BoolProperty(
        name="Expanded",
        default=True
    )


# ------------------------------------------------------------------------
#    Add-on Preferences
# ------------------------------------------------------------------------

def draw_rule_headers(layout):
    """Helper function to draw spreadsheet-style column headers for triggers."""
    h_row = layout.row(align=True)
    h_row.label(text="", icon='BLANK1')
    
    prop_h = h_row.row(align=True)
    prop_h.column().label(text="Script")
    prop_h.column().label(text="Trigger")
    prop_h.column().label(text="Run In Files")
    prop_h.column().label(text="Skip Files")
    
    h_row.label(text="", icon='BLANK1')
    h_row.label(text="", icon='BLANK1')
    h_row.label(text="", icon='BLANK1')

class AutomatonPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    
    panel_tab_name: bpy.props.StringProperty(
        name="Tab Name",
        description="Name of the N-Panel tab",
        default="Automaton",
        update=update_panel_category
    )
    show_in_view3d: bpy.props.BoolProperty(
        name="Show in 3D Viewport",
        description="Display the Automaton panel in the 3D Viewport",
        default=True
    )
    show_in_vse: bpy.props.BoolProperty(
        name="Show in Sequence Editor",
        description="Display the Automaton panel in the Video Sequence Editor",
        default=True
    )
    
    folders: bpy.props.CollectionProperty(type=AutomatonFolder)
    
    general_scripts_path: bpy.props.StringProperty(
        name="Global Scripts Directory",
        description="Path to scripts for files not matched to any specific project",
        subtype='DIR_PATH',
        update=trigger_load_general
    )
    general_rules: bpy.props.CollectionProperty(type=AutomatonRule)
    general_expanded: bpy.props.BoolProperty(
        name="Global Expanded",
        default=True
    )

    def draw(self, context):
        layout = self.layout
        
        box = layout.box()
        box.label(text="General Settings", icon='PREFERENCES')
        row = box.row(align=True)
        row.prop(self, "panel_tab_name")
        row = box.row()
        row.prop(self, "show_in_view3d")
        row.prop(self, "show_in_vse")
        
        layout.separator()
        
        box = layout.box()
        row = box.row(align=True)
        row.prop(self, "general_expanded", icon='TRIA_DOWN' if self.general_expanded else 'TRIA_RIGHT', text="", emboss=False)
        row.label(text="Global Configuration")
        
        if self.general_expanded:
            inner_box = box.box()
            gen_col = inner_box.column(align=True)
            gen_col.label(text="Applies to any blend file that does not match a configured project below.", icon='INFO')
            
            gen_split = inner_box.split(factor=0.3)
            gen_split.label(text="Scripts Directory:")
            gen_row = gen_split.row(align=True)
            gen_row.prop(self, "general_scripts_path", text="")
            clear_gen_op = gen_row.operator(AUTOMATON_OT_clear_string.bl_idname, icon='X', text="")
            clear_gen_op.target = "general_scripts_path"
            
            scripts_dir = bpy.path.abspath(self.general_scripts_path) if self.general_scripts_path else ""
            if not scripts_dir or not os.path.isdir(scripts_dir):
                inner_box.label(text="Please select a valid directory.", icon='ERROR')
            else:
                inner_box.separator()
                if len(self.general_rules) == 0:
                    inner_box.label(text="No global triggers set.", icon='INFO')
                else:
                    draw_rule_headers(inner_box)
                    
                for j, rule in enumerate(self.general_rules):
                    r_row = inner_box.row(align=True)
                    icon = 'CHECKBOX_HLT' if rule.enabled else 'CHECKBOX_DEHLT'
                    toggle_op = r_row.operator(AUTOMATON_OT_toggle_rule.bl_idname, text="", icon=icon, emboss=False)
                    toggle_op.folder_index = -1
                    toggle_op.subpath_index = -1
                    toggle_op.rule_index = j
                    toggle_op.is_inherited = False
                    
                    prop_row = r_row.row(align=True)
                    prop_row.enabled = rule.enabled
                    prop_row.prop(rule, "script_file", text="")
                    prop_row.prop(rule, "handler_type", text="")
                    prop_row.prop(rule, "file_filter", text="", icon='FILTER')
                    prop_row.prop(rule, "file_exclude", text="", icon='FILTER')
                    
                    up_op = r_row.operator(AUTOMATON_OT_move_rule.bl_idname, text="", icon='TRIA_UP')
                    up_op.folder_index = -1
                    up_op.subpath_index = -1
                    up_op.rule_index = j
                    up_op.direction = 'UP'
                    
                    down_op = r_row.operator(AUTOMATON_OT_move_rule.bl_idname, text="", icon='TRIA_DOWN')
                    down_op.folder_index = -1
                    down_op.subpath_index = -1
                    up_op.rule_index = j
                    down_op.direction = 'DOWN'
                    
                    rm_rule_op = r_row.operator(AUTOMATON_OT_remove_rule.bl_idname, text="", icon='X')
                    rm_rule_op.folder_index = -1
                    rm_rule_op.subpath_index = -1
                    rm_rule_op.rule_index = j
                    
                add_rule_op = inner_box.operator(AUTOMATON_OT_add_rule.bl_idname, text="Add Global Trigger", icon='ADD')
                add_rule_op.folder_index = -1
                add_rule_op.subpath_index = -1
                
        layout.separator()
        
        proj_col = layout.column(align=True)
        proj_col.label(text="Project Configurations:")
        proj_col.label(text="Triggers that apply only to blend files saved within a project's root folder.", icon='INFO')
        
        row = layout.row()
        row.operator("automaton.add_folder", text="Add Project", icon='ADD')
        
        if len(self.folders) == 0:
            layout.label(text="No projects configured. Add one to begin.", icon='INFO')
            return
            
        for i, folder in enumerate(self.folders):
            box = layout.box()
            
            row = box.row(align=True)
            row.prop(folder, "expanded", icon='TRIA_DOWN' if folder.expanded else 'TRIA_RIGHT', text="", emboss=False)
            row.prop(folder, "name", text="")
            
            remove_op = row.operator(AUTOMATON_OT_remove_folder.bl_idname, text="", icon='X')
            remove_op.index = i
            
            if folder.expanded:
                inner_box = box.box()
                
                root_split = inner_box.split(factor=0.3)
                root_split.label(text="Project Root:")
                root_row = root_split.row(align=True)
                root_row.prop(folder, "project_root", text="")
                clear_root_op = root_row.operator(AUTOMATON_OT_clear_string.bl_idname, icon='X', text="")
                clear_root_op.target = "project_root"
                clear_root_op.folder_index = i
                
                path_split = inner_box.split(factor=0.3)
                path_split.label(text="Scripts Sub-path:")
                path_row = path_split.row(align=True)
                path_row.prop(folder, "scripts_rel_path", text="")
                pick_op = path_row.operator("automaton.pick_path", icon='FILE_FOLDER', text="")
                pick_op.folder_index = i
                pick_op.subpath_index = -1
                clear_path_op = path_row.operator(AUTOMATON_OT_clear_string.bl_idname, icon='X', text="")
                clear_path_op.target = "scripts_rel_path"
                clear_path_op.folder_index = i
                
                scripts_dir = core.get_scripts_dir(folder)
                
                if not scripts_dir or not os.path.isdir(scripts_dir):
                    inner_box.label(text="Valid folder not found at combined path.", icon='ERROR')
                    continue
                    
                inner_box.separator()
                
                root_col = inner_box.column(align=True)
                root_col.label(text="Project Triggers:")
                root_col.label(text="Default scripts to run for this project. They are inherited by Subpaths.", icon='INFO')
                
                if len(folder.rules) == 0:
                    inner_box.label(text="No root triggers set.", icon='INFO')
                else:
                    draw_rule_headers(inner_box)
                    
                for j, rule in enumerate(folder.rules):
                    r_row = inner_box.row(align=True)
                    icon = 'CHECKBOX_HLT' if rule.enabled else 'CHECKBOX_DEHLT'
                    toggle_op = r_row.operator(AUTOMATON_OT_toggle_rule.bl_idname, text="", icon=icon, emboss=False)
                    toggle_op.folder_index = i
                    toggle_op.subpath_index = -1
                    toggle_op.rule_index = j
                    toggle_op.is_inherited = False
                    
                    prop_row = r_row.row(align=True)
                    prop_row.enabled = rule.enabled
                    prop_row.prop(rule, "script_file", text="")
                    prop_row.prop(rule, "handler_type", text="")
                    prop_row.prop(rule, "file_filter", text="", icon='FILTER')
                    prop_row.prop(rule, "file_exclude", text="", icon='FILTER')
                    
                    up_op = r_row.operator(AUTOMATON_OT_move_rule.bl_idname, text="", icon='TRIA_UP')
                    up_op.folder_index = i
                    up_op.subpath_index = -1
                    up_op.rule_index = j
                    up_op.direction = 'UP'
                    
                    down_op = r_row.operator(AUTOMATON_OT_move_rule.bl_idname, text="", icon='TRIA_DOWN')
                    down_op.folder_index = i
                    down_op.subpath_index = -1
                    down_op.rule_index = j
                    down_op.direction = 'DOWN'
                    
                    rm_rule_op = r_row.operator(AUTOMATON_OT_remove_rule.bl_idname, text="", icon='X')
                    rm_rule_op.folder_index = i
                    rm_rule_op.subpath_index = -1
                    rm_rule_op.rule_index = j
                    
                add_rule_op = inner_box.operator(AUTOMATON_OT_add_rule.bl_idname, text="Add Project Trigger", icon='ADD')
                add_rule_op.folder_index = i
                add_rule_op.subpath_index = -1
                
                inner_box.separator()
                sp_col = inner_box.column(align=True)
                sp_col.label(text="Subpath Triggers:")
                sp_col.label(text="Triggers defined here append to the project rules. Inherited rules can be disabled.", icon='INFO')
                
                for k, sp in enumerate(folder.subpaths):
                    sp_box = inner_box.box()
                    sp_row = sp_box.row(align=True)
                    sp_row.prop(sp, "expanded", icon='TRIA_DOWN' if sp.expanded else 'TRIA_RIGHT', text="", emboss=False)
                    sp_row.prop(sp, "rel_path", text="")
                    
                    pick_sp_op = sp_row.operator(AUTOMATON_OT_pick_path.bl_idname, icon='FILE_FOLDER', text="")
                    pick_sp_op.folder_index = i
                    pick_sp_op.subpath_index = k
                    
                    rm_sp_op = sp_row.operator(AUTOMATON_OT_remove_subpath.bl_idname, text="", icon='X')
                    rm_sp_op.folder_index = i
                    rm_sp_op.subpath_index = k
                    
                    if sp.expanded:
                        if len(folder.rules) > 0:
                            sp_box.label(text="Inherited Project Triggers:", icon='LIBRARY_DATA_DIRECT')
                            draw_rule_headers(sp_box)
                            
                            for j, inh_rule in enumerate(sp.inherited_rules):
                                r_row = sp_box.row(align=True)
                                icon = 'CHECKBOX_HLT' if inh_rule.enabled else 'CHECKBOX_DEHLT'
                                toggle_op = r_row.operator(AUTOMATON_OT_toggle_rule.bl_idname, text="", icon=icon, emboss=False)
                                toggle_op.folder_index = i
                                toggle_op.subpath_index = k
                                toggle_op.rule_index = j
                                toggle_op.is_inherited = True
                                
                                handler_label = inh_rule.handler_type
                                try:
                                    handler_label = AutomatonRule.bl_rna.properties['handler_type'].enum_items[inh_rule.handler_type].name
                                except: pass
                                
                                prop_row = r_row.row(align=True)
                                prop_row.enabled = inh_rule.enabled
                                
                                script_display = os.path.splitext(inh_rule.script_file)[0]
                                
                                prop_row.column().label(text=script_display)
                                prop_row.column().label(text=handler_label)
                                prop_row.column().label(text=inh_rule.file_filter, icon='FILTER' if inh_rule.file_filter else 'NONE')
                                prop_row.column().label(text=inh_rule.file_exclude, icon='FILTER' if inh_rule.file_exclude else 'NONE')
                                
                                r_row.label(text="", icon='BLANK1')
                                r_row.label(text="", icon='BLANK1')
                                r_row.label(text="", icon='BLANK1')
                                
                        sp_box.separator()
                        sp_box.label(text="Additional Subpath Triggers:", icon='PLUS')
                        
                        if len(sp.rules) == 0:
                            sp_box.label(text="No additional triggers set.", icon='INFO')
                        else:
                            draw_rule_headers(sp_box)
                            
                        for j, rule in enumerate(sp.rules):
                            r_row = sp_box.row(align=True)
                            icon = 'CHECKBOX_HLT' if rule.enabled else 'CHECKBOX_DEHLT'
                            toggle_op = r_row.operator(AUTOMATON_OT_toggle_rule.bl_idname, text="", icon=icon, emboss=False)
                            toggle_op.folder_index = i
                            toggle_op.subpath_index = k
                            toggle_op.rule_index = j
                            toggle_op.is_inherited = False
                            
                            prop_row = r_row.row(align=True)
                            prop_row.enabled = rule.enabled
                            prop_row.prop(rule, "script_file", text="")
                            prop_row.prop(rule, "handler_type", text="")
                            prop_row.prop(rule, "file_filter", text="", icon='FILTER')
                            prop_row.prop(rule, "file_exclude", text="", icon='FILTER')
                            
                            up_op = r_row.operator(AUTOMATON_OT_move_rule.bl_idname, text="", icon='TRIA_UP')
                            up_op.folder_index = i
                            up_op.subpath_index = k
                            up_op.rule_index = j
                            up_op.direction = 'UP'
                            
                            down_op = r_row.operator(AUTOMATON_OT_move_rule.bl_idname, text="", icon='TRIA_DOWN')
                            down_op.folder_index = i
                            down_op.subpath_index = k
                            down_op.rule_index = j
                            down_op.direction = 'DOWN'
                            
                            rm_rule_op = r_row.operator(AUTOMATON_OT_remove_rule.bl_idname, text="", icon='X')
                            rm_rule_op.folder_index = i
                            rm_rule_op.subpath_index = k
                            rm_rule_op.rule_index = j
                            
                        add_sp_rule_op = sp_box.operator(AUTOMATON_OT_add_rule.bl_idname, text="Add Subpath Trigger", icon='ADD')
                        add_sp_rule_op.folder_index = i
                        add_sp_rule_op.subpath_index = k
                        
                add_sp_op = inner_box.operator(AUTOMATON_OT_add_subpath.bl_idname, text="Add Subpath", icon='PLUS')
                add_sp_op.folder_index = i


# ------------------------------------------------------------------------
#    Operators
# ------------------------------------------------------------------------

class AUTOMATON_OT_run_script(bpy.types.Operator):
    bl_idname = "automaton.run_script"
    bl_label = "Run Script"
    filepath: bpy.props.StringProperty(subtype="FILE_PATH")

    def execute(self, context):
        if not os.path.exists(self.filepath):
            self.report({'ERROR'}, f"File not found: {self.filepath}")
            return {'CANCELLED'}
        try:
            with open(self.filepath, 'r', encoding='utf-8') as file:
                script_globals = globals().copy()
                script_globals["AUTOMATON_TRIGGER"] = "manual_run"
                script_globals["AUTOMATON_PROJECT"] = ""
                script_globals["AUTOMATON_SUBPATH"] = ""
                exec(compile(file.read(), self.filepath, 'exec'), script_globals)
            self.report({'INFO'}, f"Successfully ran: {os.path.basename(self.filepath)}")
        except Exception as e:
            self.report({'ERROR'}, f"Failed to run script: {e}")
            print(f"Error running {self.filepath}: {e}")
        return {'FINISHED'}

class AUTOMATON_OT_add_folder(bpy.types.Operator):
    bl_idname = "automaton.add_folder"
    bl_label = "Add Project"
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        kitsu_root = core.get_kitsu_project_root(context)
        kitsu_already_used = False
        if kitsu_root:
            try:
                abs_kitsu = os.path.normcase(os.path.abspath(bpy.path.abspath(kitsu_root)))
                for existing_folder in prefs.folders:
                    if existing_folder.project_root:
                        abs_existing = os.path.normcase(os.path.abspath(bpy.path.abspath(existing_folder.project_root)))
                        if abs_existing == abs_kitsu:
                            kitsu_already_used = True
                            break
            except Exception:
                pass
        folder = prefs.folders.add()
        folder.name = "New Project"
        if kitsu_root and not kitsu_already_used:
            folder.project_root = kitsu_root
        return {'FINISHED'}

class AUTOMATON_OT_remove_folder(bpy.types.Operator):
    bl_idname = "automaton.remove_folder"
    bl_label = "Remove Project"
    index: bpy.props.IntProperty()
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        prefs.folders.remove(self.index)
        return {'FINISHED'}

class AUTOMATON_OT_add_subpath(bpy.types.Operator):
    bl_idname = "automaton.add_subpath"
    bl_label = "Add Subpath"
    folder_index: bpy.props.IntProperty()
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        folder.subpaths.add()
        core.save_config(context, folder)
        return {'FINISHED'}

class AUTOMATON_OT_remove_subpath(bpy.types.Operator):
    bl_idname = "automaton.remove_subpath"
    bl_label = "Remove Subpath"
    folder_index: bpy.props.IntProperty()
    subpath_index: bpy.props.IntProperty()
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        folder.subpaths.remove(self.subpath_index)
        core.save_config(context, folder)
        return {'FINISHED'}

class AUTOMATON_OT_add_rule(bpy.types.Operator):
    bl_idname = "automaton.add_rule"
    bl_label = "Add Rule"
    folder_index: bpy.props.IntProperty(default=-1)
    subpath_index: bpy.props.IntProperty(default=-1)
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        if self.folder_index == -1:
            prefs.general_rules.add()
            core.save_general_config(context, prefs)
        else:
            folder = prefs.folders[self.folder_index]
            if self.subpath_index == -1:
                folder.rules.add()
            else:
                folder.subpaths[self.subpath_index].rules.add()
            core.save_config(context, folder)
        return {'FINISHED'}

class AUTOMATON_OT_remove_rule(bpy.types.Operator):
    bl_idname = "automaton.remove_rule"
    bl_label = "Remove Rule"
    folder_index: bpy.props.IntProperty(default=-1)
    subpath_index: bpy.props.IntProperty(default=-1)
    rule_index: bpy.props.IntProperty()
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        if self.folder_index == -1:
            prefs.general_rules.remove(self.rule_index)
            core.save_general_config(context, prefs)
        else:
            folder = prefs.folders[self.folder_index]
            if self.subpath_index == -1:
                folder.rules.remove(self.rule_index)
            else:
                folder.subpaths[self.subpath_index].rules.remove(self.rule_index)
            core.save_config(context, folder)
        return {'FINISHED'}

class AUTOMATON_OT_move_rule(bpy.types.Operator):
    bl_idname = "automaton.move_rule"
    bl_label = "Move Rule"
    folder_index: bpy.props.IntProperty(default=-1)
    subpath_index: bpy.props.IntProperty(default=-1)
    rule_index: bpy.props.IntProperty()
    direction: bpy.props.EnumProperty(items=[('UP', 'Up', ''), ('DOWN', 'Down', '')])
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        if self.folder_index == -1:
            collection = prefs.general_rules
        else:
            folder = prefs.folders[self.folder_index]
            if self.subpath_index == -1:
                collection = folder.rules
            else:
                collection = folder.subpaths[self.subpath_index].rules
        new_index = self.rule_index - 1 if self.direction == 'UP' else self.rule_index + 1
        if 0 <= new_index < len(collection):
            collection.move(self.rule_index, new_index)
            if self.folder_index == -1:
                core.save_general_config(context, prefs)
            else:
                core.save_config(context, folder)
        return {'FINISHED'}

class AUTOMATON_OT_toggle_rule(bpy.types.Operator):
    bl_idname = "automaton.toggle_rule"
    bl_label = "Toggle Rule"
    folder_index: bpy.props.IntProperty(default=-1)
    subpath_index: bpy.props.IntProperty(default=-1)
    rule_index: bpy.props.IntProperty()
    is_inherited: bpy.props.BoolProperty(default=False)
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        try:
            if self.folder_index == -1:
                rule = prefs.general_rules[self.rule_index]
                rule.enabled = not rule.enabled
            else:
                folder = prefs.folders[self.folder_index]
                if self.subpath_index == -1:
                    rule = folder.rules[self.rule_index]
                    rule.enabled = not rule.enabled
                else:
                    sp = folder.subpaths[self.subpath_index]
                    if self.is_inherited:
                        rule = sp.inherited_rules[self.rule_index]
                        rule.enabled = not rule.enabled
                    else:
                        rule = sp.rules[self.rule_index]
                        rule.enabled = not rule.enabled
        except IndexError:
            pass 
        return {'FINISHED'}

class AUTOMATON_OT_clear_string(bpy.types.Operator):
    bl_idname = "automaton.clear_string"
    bl_label = "Clear Path"
    target: bpy.props.StringProperty()
    folder_index: bpy.props.IntProperty(default=-1)
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        if self.target == "general_scripts_path":
            prefs.general_scripts_path = ""
        elif self.folder_index >= 0:
            folder = prefs.folders[self.folder_index]
            if self.target == "project_root":
                folder.project_root = ""
            elif self.target == "scripts_rel_path":
                folder.scripts_rel_path = ""
        return {'FINISHED'}

class AUTOMATON_OT_toggle_local_trigger(bpy.types.Operator):
    bl_idname = "automaton.toggle_local_trigger"
    bl_label = "Toggle Local Trigger"
    trigger_id: bpy.props.StringProperty()
    def execute(self, context):
        scene = context.scene
        idx = -1
        for i, item in enumerate(scene.automaton_disabled_triggers):
            if item.trigger_id == self.trigger_id:
                idx = i
                break
        if idx != -1:
            scene.automaton_disabled_triggers.remove(idx)
        else:
            new_item = scene.automaton_disabled_triggers.add()
            new_item.trigger_id = self.trigger_id
        return {'FINISHED'}

class AUTOMATON_OT_pick_path(bpy.types.Operator):
    bl_idname = "automaton.pick_path"
    bl_label = "Pick Folder"
    directory: bpy.props.StringProperty(subtype="DIR_PATH", options={'SKIP_SAVE'})
    folder_index: bpy.props.IntProperty(options={'HIDDEN', 'SKIP_SAVE'})
    subpath_index: bpy.props.IntProperty(default=-1, options={'HIDDEN', 'SKIP_SAVE'})
    def invoke(self, context, event):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        current_dir = bpy.path.abspath(folder.project_root) if folder.project_root else "//"
        if self.subpath_index == -1:
            target_dir = core.get_scripts_dir(folder)
            if target_dir and os.path.exists(target_dir):
                current_dir = target_dir
        else:
            sp = folder.subpaths[self.subpath_index]
            if current_dir and sp.rel_path:
                combined = os.path.normpath(os.path.join(current_dir, sp.rel_path))
                if os.path.isdir(combined):
                    current_dir = combined
        if current_dir and not current_dir.endswith(os.sep):
            current_dir += os.sep
        self.directory = current_dir
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
        
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        if folder.project_root:
            try:
                abs_root = os.path.abspath(bpy.path.abspath(folder.project_root))
                abs_dir = os.path.abspath(bpy.path.abspath(self.directory))
                rel = os.path.relpath(abs_dir, abs_root)
                rel = rel.replace('\\', '/')
                if rel == ".":
                    rel = ""
                result_path = rel
            except ValueError:
                result_path = self.directory
        else:
            result_path = self.directory
        if self.subpath_index == -1:
            folder.scripts_rel_path = result_path
        else:
            folder.subpaths[self.subpath_index].rel_path = result_path
        return {'FINISHED'}

# ------------------------------------------------------------------------
#    Panels
# ------------------------------------------------------------------------

class AUTOMATON_PT_panel_base:
    bl_label = "Automaton Scripts"
    bl_region_type = 'UI'
    bl_category = 'Automaton'

    def draw_scripts_box(self, layout, context, scripts_dir, rules, title):
        py_files = [f for f in os.listdir(scripts_dir) if f.endswith('.py')]
        if not py_files:
            return False
            
        valid_scripts = {}
        for py_file in py_files:
            script_rules = [r for r in rules if r.script_file == py_file]
            if script_rules:
                valid_scripts[py_file] = script_rules

        if not valid_scripts:
            return False
            
        box = layout.box()
        box.label(text=title, icon='FILE_FOLDER')
        
        col = box.column()
        scene = context.scene
        disabled_local = [d.trigger_id for d in scene.automaton_disabled_triggers]

        for py_file in sorted(valid_scripts.keys()):
            script_box = col.box()
            full_path = os.path.join(scripts_dir, py_file)
            display_name = os.path.splitext(py_file)[0]
            
            op = script_box.operator(AUTOMATON_OT_run_script.bl_idname, text=display_name, icon='PLAY')
            op.filepath = full_path
            
            active_triggers = [r for r in valid_scripts[py_file] if getattr(r, 'enabled', True)]
            for r in active_triggers:
                trigger_id = f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}"
                is_disabled = trigger_id in disabled_local
                try:
                    trigger_name = r.bl_rna.properties['handler_type'].enum_items[r.handler_type].name
                except (KeyError, AttributeError):
                    trigger_name = r.handler_type
                    
                if getattr(r, 'file_filter', ''):
                    trigger_name += f" [Run in: {r.file_filter}]"
                if getattr(r, 'file_exclude', ''):
                    trigger_name += f" [Skip: {r.file_exclude}]"
                    
                trigger_row = script_box.row(align=True)
                icon = 'CHECKBOX_DEHLT' if is_disabled else 'CHECKBOX_HLT'
                toggle_op = trigger_row.operator(AUTOMATON_OT_toggle_local_trigger.bl_idname, text="", icon=icon, emboss=False)
                toggle_op.trigger_id = trigger_id
                
                info_row = trigger_row.row()
                info_row.enabled = not is_disabled
                info_row.alignment = 'LEFT'
                info_row.label(text=f"Trigger: {trigger_name}", icon='TIME')
        return True

    def draw(self, context):
        layout = self.layout
        addon = context.preferences.addons.get(__package__)
        if not addon: return
        prefs = addon.preferences
        matched_project = False
        abs_blend_path = ""
        
        if bpy.data.filepath:
            abs_blend_path = os.path.normcase(os.path.abspath(bpy.path.abspath(bpy.data.filepath)))
            for folder in prefs.folders:
                if folder.project_root:
                    abs_project_root = os.path.normcase(os.path.abspath(bpy.path.abspath(folder.project_root)))
                    if not abs_project_root.endswith(os.sep):
                        abs_project_root += os.sep
                    if abs_blend_path.startswith(abs_project_root):
                        matched_project = True
                        break
                        
        has_valid_scripts = False
        
        for folder in prefs.folders:
            if not folder.project_root or not abs_blend_path: continue
            abs_project_root = os.path.normcase(os.path.abspath(bpy.path.abspath(folder.project_root)))
            if not abs_project_root.endswith(os.sep): abs_project_root += os.sep
            if not abs_blend_path.startswith(abs_project_root): continue
                
            scripts_dir = core.get_scripts_dir(folder)
            if scripts_dir and os.path.isdir(scripts_dir):
                active_rules = []
                best_sp_match_len = -1
                best_sp = None
                
                for sp in folder.subpaths:
                    if not sp.rel_path: continue
                    abs_sp = os.path.normcase(os.path.abspath(os.path.join(bpy.path.abspath(folder.project_root), sp.rel_path)))
                    if not abs_sp.endswith(os.sep): abs_sp += os.sep
                    if abs_blend_path.startswith(abs_sp):
                        if len(abs_sp) > best_sp_match_len:
                            best_sp_match_len = len(abs_sp)
                            best_sp = sp
                            
                if best_sp:
                    disabled_ids = [f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}" for r in best_sp.inherited_rules if not r.enabled]
                    disabled_ids.extend([d.rule_id for d in best_sp.disabled_project_rules])
                    for r in folder.rules:
                        r_id = f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}"
                        if r_id not in disabled_ids:
                            active_rules.append(r)
                    for r in best_sp.rules:
                        active_rules.append(r)
                else:
                    active_rules = [r for r in folder.rules]
                
                title = folder.name if folder.name else (os.path.basename(scripts_dir) or scripts_dir)
                if self.draw_scripts_box(layout, context, scripts_dir, active_rules, title):
                    has_valid_scripts = True
                    
        if not matched_project and prefs.general_scripts_path:
            scripts_dir = bpy.path.abspath(prefs.general_scripts_path)
            if scripts_dir and os.path.isdir(scripts_dir):
                if self.draw_scripts_box(layout, context, scripts_dir, prefs.general_rules, f"Global: {os.path.basename(scripts_dir) or scripts_dir}"):
                    has_valid_scripts = True

        if len(prefs.folders) == 0 and not prefs.general_scripts_path:
            layout.label(text="No configuration added.", icon='ERROR')
            layout.operator("preferences.addon_show", text="Open Preferences").module = __package__
            return
            
        if not has_valid_scripts:
            layout.label(text="No python scripts found for current context.")

class AUTOMATON_PT_view3d_panel(AUTOMATON_PT_panel_base, bpy.types.Panel):
    bl_idname = "AUTOMATON_PT_view3d_panel"
    bl_space_type = 'VIEW_3D'
    @classmethod
    def poll(cls, context):
        addon = context.preferences.addons.get(__package__)
        if addon:
            return addon.preferences.show_in_view3d
        return True

class AUTOMATON_PT_vse_panel(AUTOMATON_PT_panel_base, bpy.types.Panel):
    bl_idname = "AUTOMATON_PT_vse_panel"
    bl_space_type = 'SEQUENCE_EDITOR'
    @classmethod
    def poll(cls, context):
        addon = context.preferences.addons.get(__package__)
        if addon:
            return addon.preferences.show_in_vse
        return True


classes = (
    AutomatonRule,
    AutomatonInheritedRule,
    AutomatonDisabledRule,
    AutomatonLocalOverride,
    AutomatonSubpath,
    AutomatonFolder,
    AutomatonPreferences,
    AUTOMATON_OT_run_script,
    AUTOMATON_OT_add_folder,
    AUTOMATON_OT_remove_folder,
    AUTOMATON_OT_add_subpath,
    AUTOMATON_OT_remove_subpath,
    AUTOMATON_OT_add_rule,
    AUTOMATON_OT_remove_rule,
    AUTOMATON_OT_move_rule,
    AUTOMATON_OT_toggle_rule,
    AUTOMATON_OT_clear_string,
    AUTOMATON_OT_toggle_local_trigger,
    AUTOMATON_OT_pick_path,
    AUTOMATON_PT_view3d_panel,
    AUTOMATON_PT_vse_panel,
)