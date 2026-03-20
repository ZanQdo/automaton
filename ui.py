import bpy
import os
from . import core, properties

# ------------------------------------------------------------------------
#    UI Update Callbacks
# ------------------------------------------------------------------------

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

# ------------------------------------------------------------------------
#    UILists & Drawing Helpers
# ------------------------------------------------------------------------

class AUTOMATON_UL_rules(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        row = layout.row(align=True)
        
        # Toggle checkbox
        icon_status = 'CHECKBOX_HLT' if item.enabled else 'CHECKBOX_DEHLT'
        row.prop(item, "enabled", text="", icon=icon_status, emboss=False)
        
        # Dimmed look for disabled fields
        info_row = row.row(align=True)
        info_row.enabled = item.enabled
        
        # Script Name
        script_name = item.script_file if item.script_file and item.script_file != 'NONE' else "No Script Selected"
        info_row.label(text=script_name, icon='TEXT')
        
        # Handler / Trigger Type
        try:
            handler_label = item.bl_rna.properties['handler_type'].enum_items[item.handler_type].name
        except:
            handler_label = item.handler_type
            
        # Draw handler info with optional filter icons if filters exist
        handler_row = info_row.row(align=True)
        handler_row.alignment = 'RIGHT'
        if getattr(item, 'cooldown_hours', 0.0) > 0.0:
            cd = item.cooldown_hours
            hr_str = "hour" if cd == 1.0 else "hours"
            handler_row.operator("automaton.cooldown_icon", text="", icon='TIME', emboss=False).message = f"Every {cd:g} {hr_str}"
            
        if getattr(item, 'file_filter', "") or getattr(item, 'file_exclude', ""):
            msg = []
            if getattr(item, 'file_filter', ""): msg.append(f"Include: {item.file_filter}")
            if getattr(item, 'file_exclude', ""): msg.append(f"Exclude: {item.file_exclude}")
            handler_row.operator("automaton.filter_icon", text="", icon='FILTER', emboss=False).message = " | ".join(msg)
            
        handler_row.label(text=handler_label)


class AUTOMATON_UL_inherited_rules(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        row = layout.row(align=True)
        
        # Toggle inheritance
        icon_status = 'CHECKBOX_HLT' if item.enabled else 'CHECKBOX_DEHLT'
        row.prop(item, "enabled", text="", icon=icon_status, emboss=False)
        
        # Dimmed look for disabled fields
        info_row = row.row(align=True)
        info_row.enabled = item.enabled
        
        script_display = os.path.splitext(item.script_file)[0] if item.script_file else "No Script"
        info_row.label(text=script_display, icon='LINKED')
        
        try:
            handler_label = properties.AutomatonRule.bl_rna.properties['handler_type'].enum_items[item.handler_type].name
        except: 
            handler_label = item.handler_type
            
        handler_row = info_row.row(align=True)
        handler_row.alignment = 'RIGHT'
        if getattr(item, 'cooldown_hours', 0.0) > 0.0:
            cd = item.cooldown_hours
            hr_str = "hour" if cd == 1.0 else "hours"
            handler_row.operator("automaton.cooldown_icon", text="", icon='TIME', emboss=False).message = f"Every {cd:g} {hr_str}"
            
        if getattr(item, 'file_filter', "") or getattr(item, 'file_exclude', ""):
            msg = []
            if getattr(item, 'file_filter', ""): msg.append(f"Include: {item.file_filter}")
            if getattr(item, 'file_exclude', ""): msg.append(f"Exclude: {item.file_exclude}")
            handler_row.operator("automaton.filter_icon", text="", icon='FILTER', emboss=False).message = " | ".join(msg)
            
        handler_row.label(text=handler_label)

def draw_rule_details(layout, rule):
    """Draws a clean property split form for the selected rule in the UIList"""
    box = layout.box()
    if not rule:
        return
        
    col = box.column()
    
    # We create a manual split function to place the icon strictly between the label and the input
    def draw_row(prop_name, label_text, icon_name):
        split = col.split(factor=0.4)
        
        left = split.row()
        left.alignment = 'RIGHT'
        left.label(text=label_text)
        
        right = split.row(align=True)
        right.label(icon=icon_name)
        right.prop(rule, prop_name, text="")
        
    draw_row("script_file", "Script", 'TEXT')
    draw_row("handler_type", "Event", 'PLAY')
    draw_row("cooldown_hours", "Cooldown (Hours)", 'TIME')
    draw_row("file_filter", "Include Filters", 'FILTER')
    draw_row("file_exclude", "Exclude Filters", 'FILTER')


# ------------------------------------------------------------------------
#    Add-on Preferences
# ------------------------------------------------------------------------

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
    
    folders: bpy.props.CollectionProperty(type=properties.AutomatonFolder)
    
    general_scripts_path: bpy.props.StringProperty(
        name="Global Scripts Directory",
        description="Path to scripts for files not matched to any specific project",
        update=properties.trigger_load_general
    )
    general_rules: bpy.props.CollectionProperty(type=properties.AutomatonRule)
    general_active_index: bpy.props.IntProperty()
    general_expanded: bpy.props.BoolProperty(
        name="Global Expanded",
        default=True
    )

    def draw(self, context):
        layout = self.layout
        
        self.draw_general_settings(layout)
        layout.separator()
        self.draw_global_config(layout)
        layout.separator()
        self.draw_project_configs(layout)

    def draw_general_settings(self, layout):
        box = layout.box()
        box.label(text="General Settings", icon='PREFERENCES')
        
        col = box.column()
        col.use_property_split = True
        col.use_property_decorate = False
        
        col.prop(self, "panel_tab_name")
        col.prop(self, "show_in_view3d")
        col.prop(self, "show_in_vse")

    def draw_global_config(self, layout):
        box = layout.box()
        row = box.row(align=True)
        row.prop(self, "general_expanded", icon='TRIA_DOWN' if self.general_expanded else 'TRIA_RIGHT', text="", emboss=False)
        row.label(text="Global Configuration")
        
        if not self.general_expanded:
            return
            
        col = box.column()
        col.label(text="Applies to any blend file that does not match a configured project below.", icon='INFO')
        
        # Path configuration
        path_row = col.row(align=True)
        path_row.prop(self, "general_scripts_path", text="Scripts Directory")
        
        pick_gen_op = path_row.operator("automaton.pick_absolute_path", icon='FILE_FOLDER', text="")
        pick_gen_op.target = "general_scripts_path"
        pick_gen_op.folder_index = -1
        
        clear_gen_op = path_row.operator("automaton.clear_string", icon='X', text="")
        clear_gen_op.target = "general_scripts_path"
        
        scripts_dir = bpy.path.abspath(self.general_scripts_path) if self.general_scripts_path else ""
        if not scripts_dir or not os.path.isdir(scripts_dir):
            err_box = col.box()
            err_box.alert = True
            err_box.label(text="Please select a valid directory to continue.", icon='ERROR')
            return
            
        col.separator()
        col.label(text="Global Triggers:", icon='TIME')
        
        # UIList
        list_row = col.row()
        list_row.template_list("AUTOMATON_UL_rules", "", self, "general_rules", self, "general_active_index", rows=4)
        
        # UIList Controls
        ctrl_col = list_row.column(align=True)
        add_rule_op = ctrl_col.operator("automaton.add_rule", text="", icon='ADD')
        add_rule_op.folder_index = -1
        add_rule_op.subpath_index = -1
        
        rm_rule_op = ctrl_col.operator("automaton.remove_rule", text="", icon='REMOVE')
        rm_rule_op.folder_index = -1
        rm_rule_op.subpath_index = -1
        
        ctrl_col.separator()
        up_op = ctrl_col.operator("automaton.move_rule", text="", icon='TRIA_UP')
        up_op.folder_index = -1
        up_op.subpath_index = -1
        up_op.direction = 'UP'
        
        down_op = ctrl_col.operator("automaton.move_rule", text="", icon='TRIA_DOWN')
        down_op.folder_index = -1
        down_op.subpath_index = -1
        down_op.direction = 'DOWN'

        # Rule Details Panel
        if len(self.general_rules) > 0 and self.general_active_index < len(self.general_rules):
            draw_rule_details(col, self.general_rules[self.general_active_index])

    def draw_project_configs(self, layout):
        proj_col = layout.column(align=True)
        proj_col.label(text="Project Configurations:")
        proj_col.label(text="Triggers that apply only to blend files saved within a project's root folder.", icon='INFO')
        
        row = layout.row()
        row.operator("automaton.add_folder", text="Add New Project", icon='NEWFOLDER')
        
        if len(self.folders) == 0:
            empty_box = layout.box()
            empty_box.label(text="No projects configured. Click 'Add New Project' to begin.", icon='INFO')
            return
            
        for i, folder in enumerate(self.folders):
            box = layout.box()
            row = box.row(align=True)
            row.prop(folder, "expanded", icon='TRIA_DOWN' if folder.expanded else 'TRIA_RIGHT', text="", emboss=False)
            row.prop(folder, "name", text="")
            
            remove_op = row.operator("automaton.remove_folder", text="", icon='X')
            remove_op.index = i
            
            if folder.expanded:
                self.draw_single_project(box, folder, i)

    def draw_single_project(self, box, folder, folder_idx):
        col = box.column()
        
        # Paths Setup
        col.label(text="Paths:", icon='FILE_FOLDER')
        path_box = col.box()
        path_col = path_box.column()
        path_col.use_property_split = True
        path_col.use_property_decorate = False
        
        root_row = path_col.row(align=True)
        root_row.prop(folder, "project_root", text="Project Root")
        
        pick_root_op = root_row.operator("automaton.pick_absolute_path", icon='FILE_FOLDER', text="")
        pick_root_op.target = "project_root"
        pick_root_op.folder_index = folder_idx
        
        clear_root_op = root_row.operator("automaton.clear_string", icon='X', text="")
        clear_root_op.target = "project_root"
        clear_root_op.folder_index = folder_idx
        
        script_row = path_col.row(align=True)
        script_row.prop(folder, "scripts_rel_path", text="Scripts Sub-path")
        pick_op = script_row.operator("automaton.pick_path", icon='FILE_FOLDER', text="")
        pick_op.folder_index = folder_idx
        pick_op.subpath_index = -1
        clear_path_op = script_row.operator("automaton.clear_string", icon='X', text="")
        clear_path_op.target = "scripts_rel_path"
        clear_path_op.folder_index = folder_idx
        
        scripts_dir = core.get_scripts_dir(folder)
        if not scripts_dir or not os.path.isdir(scripts_dir):
            err_box = path_col.box()
            err_box.alert = True
            err_box.label(text="Directory not found or invalid project paths.", icon='ERROR')
            return
        
        # Display resolved absolute path subtly
        resolved_label = path_col.row()
        resolved_label.active = False
        resolved_label.alignment = 'RIGHT'
        resolved_label.label(text=f"Resolved: {scripts_dir}")
            
        col.separator()
        
        # Project Root Triggers
        col.label(text="Project Triggers (Inherited by subpaths):", icon='TIME')
        
        list_row = col.row()
        list_row.template_list("AUTOMATON_UL_rules", "", folder, "rules", folder, "active_rule_index", rows=4)
        
        ctrl_col = list_row.column(align=True)
        add_rule_op = ctrl_col.operator("automaton.add_rule", text="", icon='ADD')
        add_rule_op.folder_index = folder_idx
        add_rule_op.subpath_index = -1
        
        rm_rule_op = ctrl_col.operator("automaton.remove_rule", text="", icon='REMOVE')
        rm_rule_op.folder_index = folder_idx
        rm_rule_op.subpath_index = -1
        
        ctrl_col.separator()
        up_op = ctrl_col.operator("automaton.move_rule", text="", icon='TRIA_UP')
        up_op.folder_index = folder_idx
        up_op.subpath_index = -1
        up_op.direction = 'UP'
        
        down_op = ctrl_col.operator("automaton.move_rule", text="", icon='TRIA_DOWN')
        down_op.folder_index = folder_idx
        down_op.subpath_index = -1
        down_op.direction = 'DOWN'
        
        if len(folder.rules) > 0 and folder.active_rule_index < len(folder.rules):
            draw_rule_details(col, folder.rules[folder.active_rule_index])
            
        col.separator()
        
        # Subpaths Section
        col.label(text="Subpaths:", icon='FILE_PARENT')
        for k, sp in enumerate(folder.subpaths):
            self.draw_subpath(col, folder, sp, folder_idx, k)
                
        add_sp_op = col.operator("automaton.add_subpath", text="Add Subpath", icon='PLUS')
        add_sp_op.folder_index = folder_idx

    def draw_subpath(self, layout, folder, sp, folder_idx, subpath_idx):
        sp_box = layout.box()
        sp_row = sp_box.row(align=True)
        sp_row.prop(sp, "expanded", icon='TRIA_DOWN' if sp.expanded else 'TRIA_RIGHT', text="", emboss=False)
        sp_row.prop(sp, "rel_path", text="", icon='FILE_FOLDER')
        
        pick_sp_op = sp_row.operator("automaton.pick_path", icon='FILE_FOLDER', text="")
        pick_sp_op.folder_index = folder_idx
        pick_sp_op.subpath_index = subpath_idx
        
        rm_sp_op = sp_row.operator("automaton.remove_subpath", text="", icon='X')
        rm_sp_op.folder_index = folder_idx
        rm_sp_op.subpath_index = subpath_idx
        
        if not sp.expanded:
            return
            
        sp_col = sp_box.column()
        sp_col.separator()
            
        # Inherited Rules list
        if len(folder.rules) > 0:
            sp_col.label(text="Inherited Triggers:", icon='LINKED')
            sp_col.template_list("AUTOMATON_UL_inherited_rules", "", sp, "inherited_rules", sp, "active_inherited_index", rows=max(2, len(sp.inherited_rules)))
            sp_col.separator()
            
        # Subpath specific rules
        sp_col.label(text="Additional Triggers:", icon='PLUS')
        
        list_row = sp_col.row()
        list_row.template_list("AUTOMATON_UL_rules", "", sp, "rules", sp, "active_rule_index", rows=3)
        
        ctrl_col = list_row.column(align=True)
        add_sp_rule_op = ctrl_col.operator("automaton.add_rule", text="", icon='ADD')
        add_sp_rule_op.folder_index = folder_idx
        add_sp_rule_op.subpath_index = subpath_idx
        
        rm_sp_rule_op = ctrl_col.operator("automaton.remove_rule", text="", icon='REMOVE')
        rm_sp_rule_op.folder_index = folder_idx
        rm_sp_rule_op.subpath_index = subpath_idx
        
        ctrl_col.separator()
        sp_up_op = ctrl_col.operator("automaton.move_rule", text="", icon='TRIA_UP')
        sp_up_op.folder_index = folder_idx
        sp_up_op.subpath_index = subpath_idx
        sp_up_op.direction = 'UP'
        
        sp_down_op = ctrl_col.operator("automaton.move_rule", text="", icon='TRIA_DOWN')
        sp_down_op.folder_index = folder_idx
        sp_down_op.subpath_index = subpath_idx
        sp_down_op.direction = 'DOWN'

        if len(sp.rules) > 0 and sp.active_rule_index < len(sp.rules):
            draw_rule_details(sp_col, sp.rules[sp.active_rule_index])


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
        
        # Clean folder header
        header_row = box.row()
        header_row.label(text=title, icon='FILE_FOLDER')
        
        col = box.column()
        scene = context.scene
        disabled_local = [d.trigger_id for d in scene.automaton_disabled_triggers]

        for py_file in sorted(valid_scripts.keys()):
            script_col = col.column(align=True)
            
            full_path = os.path.join(scripts_dir, py_file)
            display_name = os.path.splitext(py_file)[0]
            
            # Big playable script button
            btn_row = script_col.row(align=True)
            btn_row.scale_y = 1.2
            op = btn_row.operator("automaton.run_script", text=display_name, icon='PLAY')
            op.filepath = full_path
            
            active_triggers = [r for r in valid_scripts[py_file] if getattr(r, 'enabled', True)]
            if active_triggers:
                # Sub-list of triggers cleanly indented below the script
                for r in active_triggers:
                    trigger_id = f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}"
                    is_disabled = trigger_id in disabled_local
                    try:
                        trigger_name = r.bl_rna.properties['handler_type'].enum_items[r.handler_type].name
                    except (KeyError, AttributeError):
                        trigger_name = r.handler_type
                        
                    trig_row = script_col.row(align=True)
                    
                    # Create an indent
                    trig_row.separator(factor=2.0)
                    
                    icon = 'CHECKBOX_DEHLT' if is_disabled else 'CHECKBOX_HLT'
                    toggle_op = trig_row.operator("automaton.toggle_local_trigger", text="", icon=icon, emboss=False)
                    toggle_op.trigger_id = trigger_id
                    
                    info_row = trig_row.row(align=True)
                    info_row.enabled = not is_disabled
                    
                    # Optional Icons (Cooldown)
                    if getattr(r, 'cooldown_hours', 0.0) > 0.0:
                        cd = getattr(r, 'cooldown_hours', 0.0)
                        hr_str = "h" if cd == 1.0 else "h"
                        info_row.operator("automaton.cooldown_icon", text="", icon='TIME', emboss=False).message = f"Every {cd:g}{hr_str}"
                        
                    info_row.label(text=trigger_name)
                    
            # A little space before the next script
            col.separator(factor=0.5)
            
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
            layout.operator("preferences.addon_show", text="Open Preferences", icon='PREFERENCES').module = __package__
            return
            
        if not has_valid_scripts:
            layout.label(text="No active scripts found", icon='INFO')
            layout.label(text="for this file's context.")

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
    AUTOMATON_UL_rules,
    AUTOMATON_UL_inherited_rules,
    AutomatonPreferences,
    AUTOMATON_PT_view3d_panel,
    AUTOMATON_PT_vse_panel,
)