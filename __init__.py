import bpy
import os
import traceback

# ------------------------------------------------------------------------
#    Properties & Data
# ------------------------------------------------------------------------

def get_available_scripts(self, context):
    """Callback to populate the EnumProperty with scripts from the directory."""
    try:
        prefs = context.preferences.addons[__package__].preferences
        scripts_dir = bpy.path.abspath(prefs.scripts_directory)
        if not scripts_dir or not os.path.isdir(scripts_dir):
            return [("NONE", "None", "No valid directory")]
        
        py_files = [f for f in os.listdir(scripts_dir) if f.endswith('.py')]
        if not py_files:
            return [("NONE", "None", "No scripts found")]
            
        return [(f, os.path.splitext(f)[0], "") for f in sorted(py_files)]
    except Exception:
        return [("NONE", "None", "Error loading scripts")]

class AutomatonRule(bpy.types.PropertyGroup):
    script_file: bpy.props.EnumProperty(
        name="Script",
        items=get_available_scripts
    )
    handler_type: bpy.props.EnumProperty(
        name="Event",
        items=[
            ('load_post', "On File Load", "Run after loading a blend file"),
            ('save_pre', "Before Save", "Run before saving"),
            ('save_post', "After Save", "Run after saving"),
            ('render_pre', "Before Render", "Run before rendering starts"),
            ('render_post', "After Render", "Run after rendering finishes"),
            ('frame_change_pre', "Before Frame Change", "Run before frame change"),
            ('frame_change_post', "After Frame Change", "Run after frame change"),
            ('depsgraph_update_post', "After Depsgraph Update", "Run after scene data updates"),
        ]
    )
    enabled: bpy.props.BoolProperty(
        name="Enabled",
        default=True
    )


# ------------------------------------------------------------------------
#    Add-on Preferences
# ------------------------------------------------------------------------

class AutomatonPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    scripts_directory: bpy.props.StringProperty(
        name="Scripts Folder",
        description="Choose the folder containing your automation Python scripts",
        default="",
        subtype='DIR_PATH'
    )
    
    rules: bpy.props.CollectionProperty(type=AutomatonRule)

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "scripts_directory")
        
        scripts_dir = bpy.path.abspath(self.scripts_directory)
        
        if not scripts_dir or not os.path.isdir(scripts_dir):
            layout.label(text="Set a valid script folder above.", icon='ERROR')
            return

        layout.separator()

        # -- Automated Triggers Block --
        layout.label(text="Automated Triggers:")
        box = layout.box()
        
        if len(self.rules) == 0:
            box.label(text="No triggers set.", icon='INFO')
            
        for i, rule in enumerate(self.rules):
            row = box.row(align=True)
            row.prop(rule, "enabled", text="")
            row.prop(rule, "script_file", text="")
            row.prop(rule, "handler_type", text="")
            
            remove_op = row.operator(AUTOMATON_OT_remove_rule.bl_idname, text="", icon='X')
            remove_op.index = i
            
        box.operator(AUTOMATON_OT_add_rule.bl_idname, text="Add Trigger", icon='ADD')


# ------------------------------------------------------------------------
#    Operators
# ------------------------------------------------------------------------

class AUTOMATON_OT_run_script(bpy.types.Operator):
    """Run the selected python script"""
    bl_idname = "automaton.run_script"
    bl_label = "Run Script"
    
    filepath: bpy.props.StringProperty(subtype="FILE_PATH")

    def execute(self, context):
        if not os.path.exists(self.filepath):
            self.report({'ERROR'}, f"File not found: {self.filepath}")
            return {'CANCELLED'}
        
        try:
            with open(self.filepath, 'r', encoding='utf-8') as file:
                exec(compile(file.read(), self.filepath, 'exec'), globals())
            self.report({'INFO'}, f"Successfully ran: {os.path.basename(self.filepath)}")
        except Exception as e:
            self.report({'ERROR'}, f"Failed to run script: {e}")
            print(f"Error running {self.filepath}: {e}")
            
        return {'FINISHED'}


class AUTOMATON_OT_add_rule(bpy.types.Operator):
    """Add a new automated trigger rule"""
    bl_idname = "automaton.add_rule"
    bl_label = "Add Rule"
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        prefs.rules.add()
        return {'FINISHED'}


class AUTOMATON_OT_remove_rule(bpy.types.Operator):
    """Remove an automated trigger rule"""
    bl_idname = "automaton.remove_rule"
    bl_label = "Remove Rule"
    
    index: bpy.props.IntProperty()
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        prefs.rules.remove(self.index)
        return {'FINISHED'}


# ------------------------------------------------------------------------
#    Panels
# ------------------------------------------------------------------------

class AUTOMATON_PT_main_panel(bpy.types.Panel):
    """Creates a Panel in the 3D Viewport N-Panel"""
    bl_label = "Automaton Scripts"
    bl_idname = "AUTOMATON_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Automaton'

    def draw(self, context):
        layout = self.layout
        prefs = context.preferences.addons.get(__package__)
        
        if not prefs:
            return
            
        prefs = prefs.preferences
        scripts_dir = bpy.path.abspath(prefs.scripts_directory)
        
        if not scripts_dir or not os.path.isdir(scripts_dir):
            layout.label(text="Please set a valid script folder in Preferences.", icon='ERROR')
            layout.operator("preferences.addon_show", text="Open Preferences").module = __package__
            return

        py_files = [f for f in os.listdir(scripts_dir) if f.endswith('.py')]
        
        if not py_files:
            layout.label(text="No python scripts found.")
            return

        layout.label(text="Available Scripts:")
        
        col = layout.column(align=True)
        for py_file in sorted(py_files):
            full_path = os.path.join(scripts_dir, py_file)
            display_name = os.path.splitext(py_file)[0]
            op = col.operator(AUTOMATON_OT_run_script.bl_idname, text=display_name, icon='PLAY')
            op.filepath = full_path


# ------------------------------------------------------------------------
#    App Handlers logic
# ------------------------------------------------------------------------

def run_automated_scripts(handler_name):
    """Reads preferences and executes any script mapped to this handler_name"""
    addon_prefs = bpy.context.preferences.addons.get(__package__)
    if not addon_prefs:
        return
        
    prefs = addon_prefs.preferences
    scripts_dir = bpy.path.abspath(prefs.scripts_directory)
    
    if not scripts_dir or not os.path.isdir(scripts_dir):
        return

    for rule in prefs.rules:
        if rule.enabled and rule.handler_type == handler_name and rule.script_file != 'NONE':
            filepath = os.path.join(scripts_dir, rule.script_file)
            if os.path.exists(filepath):
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        exec(compile(f.read(), filepath, 'exec'), globals())
                except Exception as e:
                    print(f"Automaton Error [{handler_name}]: Failed to run {rule.script_file}")
                    traceback.print_exc()

# We use generic *args and **kwargs to safely wrap handlers that pass different arguments
@bpy.app.handlers.persistent
def handler_load_post(*args, **kwargs): run_automated_scripts('load_post')

@bpy.app.handlers.persistent
def handler_save_pre(*args, **kwargs): run_automated_scripts('save_pre')

@bpy.app.handlers.persistent
def handler_save_post(*args, **kwargs): run_automated_scripts('save_post')

@bpy.app.handlers.persistent
def handler_render_pre(*args, **kwargs): run_automated_scripts('render_pre')

@bpy.app.handlers.persistent
def handler_render_post(*args, **kwargs): run_automated_scripts('render_post')

@bpy.app.handlers.persistent
def handler_frame_change_pre(*args, **kwargs): run_automated_scripts('frame_change_pre')

@bpy.app.handlers.persistent
def handler_frame_change_post(*args, **kwargs): run_automated_scripts('frame_change_post')

@bpy.app.handlers.persistent
def handler_depsgraph_update_post(*args, **kwargs): run_automated_scripts('depsgraph_update_post')


def register_handlers():
    bpy.app.handlers.load_post.append(handler_load_post)
    bpy.app.handlers.save_pre.append(handler_save_pre)
    bpy.app.handlers.save_post.append(handler_save_post)
    bpy.app.handlers.render_pre.append(handler_render_pre)
    bpy.app.handlers.render_post.append(handler_render_post)
    bpy.app.handlers.frame_change_pre.append(handler_frame_change_pre)
    bpy.app.handlers.frame_change_post.append(handler_frame_change_post)
    bpy.app.handlers.depsgraph_update_post.append(handler_depsgraph_update_post)

def unregister_handlers():
    handlers_map = [
        (bpy.app.handlers.load_post, handler_load_post),
        (bpy.app.handlers.save_pre, handler_save_pre),
        (bpy.app.handlers.save_post, handler_save_post),
        (bpy.app.handlers.render_pre, handler_render_pre),
        (bpy.app.handlers.render_post, handler_render_post),
        (bpy.app.handlers.frame_change_pre, handler_frame_change_pre),
        (bpy.app.handlers.frame_change_post, handler_frame_change_post),
        (bpy.app.handlers.depsgraph_update_post, handler_depsgraph_update_post),
    ]
    for handler_list, func in handlers_map:
        if func in handler_list:
            handler_list.remove(func)


# ------------------------------------------------------------------------
#    Registration
# ------------------------------------------------------------------------

classes = (
    AutomatonRule,
    AutomatonPreferences,
    AUTOMATON_OT_run_script,
    AUTOMATON_OT_add_rule,
    AUTOMATON_OT_remove_rule,
    AUTOMATON_PT_main_panel,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    register_handlers()

def unregister():
    unregister_handlers()
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

if __name__ == "__main__":
    register()