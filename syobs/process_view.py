"""Task Manager-style application list with quick resource triage."""
from ui import Gtk,Gio,GLib
from gi.repository import Gdk,GObject,Graphene
import os
from functools import cmp_to_key
import processes
import window_picker


def size(value):
    if value is None: return '—'
    for unit in ('B','KiB','MiB','GiB','TiB'):
        if value<1024: return f'{value:.1f} {unit}'
        value/=1024
    return f'{value:.1f} PiB'


class ResourceCard(Gtk.Button):
    def __init__(self,title,icon):
        super().__init__(); self.add_css_class('flat'); self.add_css_class('syobs-metric')
        box=Gtk.Box(spacing=7); self.set_child(box)
        label=Gtk.Label(label=title,xalign=0); label.add_css_class('syobs-muted'); box.append(label)
        self.value=Gtk.Label(label='—',xalign=0); self.value.add_css_class('syobs-value'); box.append(self.value)
    def update(self,value,note,fraction=None):
        self.value.set_text(value)
        self.set_tooltip_text(note)


class Row(GObject.Object):
    payload=GObject.Property(type=object)
    branch=GObject.Property(type=str,default='')
    disclosure=GObject.Property(type=str,default='')


TREE, GROUPED, FLAT=range(3)


class ProcessPanel(Gtk.Box):
    def __init__(self,window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=10,vexpand=True)
        self.window=window; self.items={}; self.raw=[]; self.query=''; self.closed=False; self.stopping=False
        self.highlighted=frozenset(); self.bound_cells={}; self.context_menu=None; self.pinned=set()
        self.collapsed=set(); self.search_collapsed=set()
        self.vm_panel=None; self.open_gpu=lambda:None; self.open_tasks=lambda:None; self.data_fresh=True
        css=Gtk.CssProvider(); css.load_from_data(b'''
          .syobs-metric { padding: 7px 8px; border-radius: 3px; }
          .syobs-tasks { background: #191d23; color: #e5e9ef; }
          .syobs-tasks row:selected { background: #35495f; }
          .syobs-task-cell { padding: 4px 6px; font-size: 12px; }
          .syobs-branch-toggle { min-width: 22px; min-height: 22px; padding: 0; }
          .syobs-chart-match { background: #685321; color: #ffffff; box-shadow: inset 0 -2px #ffd166; }
          .syobs-critical { color: #ffaaa4; font-weight: bold; }
        '''); Gtk.StyleContext.add_provider_for_display(window.get_display(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        summary=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,homogeneous=True,min_children_per_line=1,max_children_per_line=5,column_spacing=4,row_spacing=0); self.summary=summary; self.append(summary); self.cards={}
        for key,label,icon in [('cpu','CPU','processor-symbolic'),('memory','MEMORY','drive-harddisk-symbolic'),('gpu','GPU','video-display-symbolic'),('disk','DISK I/O','drive-harddisk-symbolic'),('temperature','TEMPERATURE','weather-clear-symbolic')]:
            button=ResourceCard(label,icon); summary.insert(button,-1); self.cards[key]=button
            if key in ('cpu','memory'): button.connect('clicked',lambda _,key=key:self.sort(key))
            elif key=='disk': button.connect('clicked',lambda _:self.sort('write'))
            elif key=='gpu': button.connect('clicked',lambda _:self.open_gpu())
            else: button.set_tooltip_text('Hottest exposed temperature sensor. Temperatures cannot be attributed reliably to individual processes.')
        self.cards['cpu'].set_tooltip_text('Sort applications by CPU usage. 100% means all logical CPUs combined.')
        self.cards['memory'].set_tooltip_text('Sort applications by resident memory. Shared memory may be counted more than once across processes.')
        self.cards['disk'].set_tooltip_text('Sort by disk writes; click Read/s or Write/s headers for individual directions.')
        self.alert=Gtk.Label(label='Collecting a second sample to identify busy applications…',xalign=0,wrap=True); self.alert.add_css_class('syobs-alert'); self.append(self.alert)
        controls=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,min_children_per_line=1,max_children_per_line=3,column_spacing=8,row_spacing=4); self.append(controls)
        self.search=Gtk.SearchEntry(placeholder_text='Search application, PID, user or command…',hexpand=True); controls.insert(self.search,-1)
        self.mode=Gtk.DropDown.new_from_strings(['Process tree','Applications (grouped)','Individual processes']); controls.insert(self.mode,-1)
        tree_controls=Gtk.Box(spacing=8); controls.insert(tree_controls,-1)
        self.mine=Gtk.CheckButton(label='Only my tasks',hexpand=True); tree_controls.append(self.mine)
        self.bulk_toggle=Gtk.Button(icon_name='go-top-symbolic')
        self.bulk_toggle.connect('clicked',lambda _:self.toggle_all_branches()); tree_controls.append(self.bulk_toggle)
        self.update_bulk_toggle(False,False)
        actions=Gtk.Box(spacing=8)
        self.end=window.button('End task…',lambda:self.confirm(False),actions); self.end.add_css_class('destructive-action')
        self.force=window.button('Force stop…',lambda:self.confirm(True),actions)
        self.end.set_sensitive(False); self.force.set_sensitive(False)
        self.store=Gio.ListStore.new(Row)
        self.filter=Gtk.CustomFilter.new(lambda row,*_:self.matches(row.payload))
        self.filtered=Gtk.FilterListModel.new(self.store,self.filter)
        self.unpinned_filter=Gtk.CustomFilter.new(lambda row,*_:row.payload['key'] not in self.pinned)
        self.unpinned=Gtk.FilterListModel.new(self.filtered,self.unpinned_filter)
        self.pinned_filter=Gtk.CustomFilter.new(lambda row,*_:row.payload['key'] in self.pinned)
        self.pinned_model=Gtk.FilterListModel.new(self.store,self.pinned_filter)
        self.sorted=Gtk.SortListModel.new(self.unpinned,None)
        self.pinned_sorted=Gtk.SortListModel.new(self.pinned_model,None)
        self.pinned_selection=Gtk.SingleSelection.new(self.pinned_sorted); self.pinned_selection.set_autoselect(False); self.pinned_selection.set_can_unselect(True)
        self.pinned_view=Gtk.ColumnView.new(self.pinned_selection); self.pinned_view.add_css_class('syobs-tasks'); self.pinned_view.set_show_row_separators(True)
        self.tree_store=Gio.ListStore.new(Row)
        self.selection=Gtk.SingleSelection.new(self.tree_store); self.selection.set_autoselect(False); self.selection.set_can_unselect(True)
        self.view=Gtk.ColumnView.new(self.selection); self.view.add_css_class('syobs-tasks'); self.view.set_show_row_separators(True)
        self.view.connect('activate',lambda _,position:self.toggle_branch(self.selection.get_item(position)))
        for view in (self.view,self.pinned_view): view.connect('unmap',lambda _:self.close_context())
        self.columns={}
        fields=[('Application / task','label',True),('CPU','cpu',False),('Memory (RSS)','memory',False),('Read/s','read',False),('Write/s','write',False),('PID','pid',False),('User','user',False)]
        for title,key,expand in fields:
            factory=Gtk.SignalListItemFactory()
            factory.connect('setup',self.setup_cell,key)
            factory.connect('bind',self.bind_cell,key)
            factory.connect('unbind',self.unbind_cell)
            column=Gtk.ColumnViewColumn.new(title,factory); column.set_resizable(True); column.set_expand(expand)
            sorter=Gtk.CustomSorter.new(lambda a,b,*_,key=key:self.compare(a.payload,b.payload,key)); column.set_sorter(sorter)
            self.view.append_column(column); self.columns[key]=column
            pinned_factory=Gtk.SignalListItemFactory()
            pinned_factory.connect('setup',self.setup_cell,key,True); pinned_factory.connect('bind',self.bind_cell,key,True); pinned_factory.connect('unbind',self.unbind_cell)
            pinned_column=Gtk.ColumnViewColumn.new(title,pinned_factory); pinned_column.set_resizable(True); pinned_column.set_expand(expand); self.pinned_view.append_column(pinned_column)
        self.sorted.set_sorter(self.view.get_sorter()); self.pinned_sorted.set_sorter(self.view.get_sorter()); self.sort('cpu')
        self.pinned_view.set_visible(False); self.append(self.pinned_view)
        scroll=Gtk.ScrolledWindow(vexpand=True,hexpand=True); scroll.set_child(self.view); self.append(scroll); self.scroller=scroll
        self.count=Gtk.Label(xalign=0,hexpand=True,ellipsize=3); self.count.add_css_class('syobs-muted'); actions.prepend(self.count); self.append(actions)
        self.selected=Gtk.Label(label='Select a task to inspect it or stop it. Click column headings to sort.',xalign=0,wrap=True,selectable=True); self.append(self.selected)
        self.expander=Gtk.Expander(label='Task details & command line')
        self.details=Gtk.Label(xalign=0,wrap=True,selectable=True); self.details.add_css_class('syobs-muted')
        detail_scroll=Gtk.ScrolledWindow(max_content_height=120,propagate_natural_height=True); detail_scroll.set_child(self.details)
        self.expander.set_child(detail_scroll); self.append(self.expander)
        self.search.connect('search-changed',lambda _:self.refilter())
        self.mine.connect('toggled',lambda _:self.refilter())
        self.mode.connect('notify::selected',self.change_mode)
        self.view.get_sorter().connect('changed',lambda *_:self.refresh_tree())
        self.selection.connect('notify::selected-item',lambda *_:self.selection_changed(self.selection,self.pinned_selection))
        self.pinned_selection.connect('notify::selected-item',lambda *_:self.selection_changed(self.pinned_selection,self.selection))
        self.filtered.connect('items-changed',lambda *_:self.update_count())

    def select_window_pid(self,pid):
        """Select only a row containing the compositor-reported process PID."""
        if type(pid) is not int or pid<=1: return False
        # A hidden row cannot be selected. Clear filters only once we know the
        # sampled process exists, and keep the current selection if it does not.
        found=any(any(m['pid']==pid for m in row.payload['members']) for row in self.items.values())
        if not found: return False
        self.search.set_text('')
        self.mine.set_active(False)
        self.open_tasks()
        row=next(row for row in self.items.values() if any(m['pid']==pid for m in row.payload['members']))
        self.set_pinned(row,True)
        index=window_picker.matching_row((self.pinned_sorted.get_item(i) for i in range(self.pinned_sorted.get_n_items())),pid)
        if index is None: return False
        self.pinned_selection.set_selected(index)
        return True

    def selection_changed(self,selection,other):
        if selection.get_selected_item() is not None: other.set_selected(Gtk.INVALID_LIST_POSITION)
        self.selected_changed()

    def selected_row(self):
        return self.pinned_selection.get_selected_item() or self.selection.get_selected_item()

    def set_pinned(self,row,pinned):
        key=row.payload['key']
        if pinned: self.pinned.add(key)
        else: self.pinned.discard(key)
        self.unpinned_filter.changed(Gtk.FilterChange.DIFFERENT)
        self.pinned_filter.changed(Gtk.FilterChange.DIFFERENT)
        self.pinned_view.set_visible(self.pinned_model.get_n_items()>0)
        selection=self.pinned_selection if pinned else self.selection
        model=selection.get_model()
        for index in range(model.get_n_items()):
            if model.get_item(index) is row:
                selection.set_selected(index); break

    def sort(self,key):
        self.view.sort_by_column(self.columns[key],Gtk.SortType.DESCENDING); self.open_tasks()
        if hasattr(self,'scroller'): GLib.idle_add(self.scroll_top)
    def scroll_top(self):
        if self.closed: return False
        if self.selection.get_n_items() and hasattr(self.view,'scroll_to'):
            self.view.scroll_to(0,None,Gtk.ListScrollFlags.NONE,None)
        else: self.scroller.get_vadjustment().set_value(0)
        return False
    def compare(self,a,b,key):
        x=a[key]; y=b[key]
        if isinstance(x,str): x=x.casefold(); y=y.casefold()
        else: x=-1 if x is None else x; y=-1 if y is None else y
        return Gtk.Ordering.SMALLER if x<y else Gtk.Ordering.LARGER if x>y else Gtk.Ordering.EQUAL
    def setup_cell(self,factory,item,key,pinned=False):
        label=Gtk.Label(xalign=0 if key in ('label','user') else 1,ellipsize=3)
        label.add_css_class('syobs-task-cell')
        label.set_width_chars(20 if key=='label' else 10 if key in ('memory','read','write') else 6)
        label.set_max_width_chars(50 if key=='label' else 18)
        if key=='label':
            box=Gtk.Box(spacing=6)
            guide=Gtk.Label(xalign=0,ellipsize=3,max_width_chars=24,visible=False); guide.add_css_class('monospace'); guide.add_css_class('syobs-muted'); box.append(guide)
            slot=Gtk.Box(width_request=22,visible=False); box.append(slot)
            toggle=Gtk.Button(icon_name='pan-down-symbolic',has_frame=False,visible=False)
            toggle.add_css_class('syobs-branch-toggle'); slot.append(toggle)
            if not pinned: toggle.connect('clicked',lambda _:self.toggle_branch(item.get_item()))
            icon=Gtk.Image.new_from_icon_name('application-x-executable-symbolic'); icon.set_pixel_size(16); box.append(icon)
            label.remove_css_class('syobs-task-cell'); box.append(label); box.add_css_class('syobs-task-cell'); item.set_child(box)
        else: item.set_child(label)
        gesture=Gtk.GestureClick.new(); gesture.set_button(3)
        gesture.connect('pressed',lambda gesture,n,x,y:self.show_context(item,x,y,pinned))
        item.get_child().add_controller(gesture)
    def highlight_contributors(self,identities):
        identities=frozenset(identities)
        if identities==self.highlighted: return
        self.highlighted=identities
        for item in self.bound_cells.values(): self.highlight_cell(item)
        # Reveal a match without changing the selected action target or filters.
        for index in range(self.selection.get_n_items()):
            if self.is_highlighted(self.selection.get_item(index).payload):
                if hasattr(self.view,'scroll_to'): self.view.scroll_to(index,None,Gtk.ListScrollFlags.NONE,None)
                break
    def is_highlighted(self,data):
        return any((m['pid'],m['start']) in self.highlighted for m in data['members'])
    def highlight_cell(self,item):
        child=item.get_child(); row=item.get_item()
        if row and self.is_highlighted(row.payload): child.add_css_class('syobs-chart-match')
        else: child.remove_css_class('syobs-chart-match')
    def close_context(self):
        if self.context_menu: self.context_menu.popdown()
    def show_context(self,item,x,y,pinned=False):
        row=item.get_item()
        if row is None: return
        view=self.pinned_view if pinned else self.view
        selection=self.pinned_selection if pinned else self.selection
        point=Graphene.Point(); point.init(x,y)
        valid,point=item.get_child().compute_point(view,point)
        if not valid: return
        self.close_context()
        selection.set_selected(item.get_position())
        model=Gio.Menu(); task=Gio.Menu(); controls=Gio.Menu()
        model.append_section(None,task); model.append_section('Process controls',controls)
        menu=Gtk.PopoverMenu.new_from_model(model)
        actions=Gio.SimpleActionGroup(); menu.insert_action_group('task',actions)
        def entry(section,name,label,callback,enabled=True):
            action=Gio.SimpleAction.new(name,None); action.set_enabled(enabled); actions.add_action(action)
            section.append(label,'task.'+name)
            def activate(*_):
                menu.popdown()
                if self.selected_row() is row: callback()
            action.connect('activate',activate)
        entry(task,'details','View details',lambda:self.expander.set_expanded(True))
        if self.mode.get_selected()==TREE and row.disclosure and self.tree_store.find(row)[0]:
            expand=row.disclosure=='pan-end-symbolic'
            entry(task,'branch','Expand branch' if expand else 'Collapse branch',lambda:self.toggle_branch(row,expand))
        pinned_now=row.payload['key'] in self.pinned
        entry(task,'pin','Unpin from top' if pinned_now else 'Pin to top',lambda:self.set_pinned(row,not pinned_now))
        paused=all(m['state'] in ('T','t') for m in row.payload['members'])
        allowed=self.data_fresh and not self.stopping and processes.can_terminate(row.payload['members'])
        entry(controls,'pause','Resume' if paused else 'Pause',lambda:self.confirm(False,not paused),allowed)
        entry(controls,'kill','Kill',lambda:self.confirm(True),allowed)
        # Anchor to the table, not a recycled cell that can unbind on refresh.
        menu.set_parent(view); self.context_menu=menu
        rect=Gdk.Rectangle(); rect.x=int(point.x); rect.y=int(point.y); rect.width=1; rect.height=1
        menu.set_pointing_to(rect); menu.set_position(Gtk.PositionType.BOTTOM)
        def closed(popover):
            popover.unparent()
            if self.context_menu is popover: self.context_menu=None
        menu.connect('closed',closed); menu.popup()
    def cell_text(self,data,key):
        value=data[key]
        prefix='≥' if key in data['partial'] else ''
        if key=='cpu': return '…' if value is None else prefix+f'{value:.1f}%'
        if key in ('memory','read','write'): return prefix+size(value)+('/s' if key!='memory' and value is not None else '')
        return str(value)
    def bind_cell(self,factory,item,key,pinned=False):
        row=item.get_item(); child=item.get_child()
        label=child.get_last_child() if key=='label' else child
        def changed(*_):
            data=row.payload; label.set_text(self.cell_text(data,key))
            if key=='label':
                icon='computer-symbolic' if data.get('vm') or data['label'].startswith('Virtual machine') else 'web-browser-symbolic' if any(name in data['label'].lower() for name in ('chromium','chrome','firefox')) else 'system-run-symbolic' if data['uid']==0 else 'application-x-executable-symbolic'
                label.get_prev_sibling().set_from_icon_name(icon)
                if data['count']>1: label.set_text(data['label']+f" ({data['count']})")
            label.set_tooltip_text(data['command'] if key=='label' else self.cell_text(data,key))
            if key=='cpu' and (data['cpu'] or 0)>=20: label.add_css_class('syobs-critical')
            else: label.remove_css_class('syobs-critical')
            self.highlight_cell(item)
        self.bound_cells[id(item)]=item
        handlers=[row.connect('notify::payload',changed)]
        if key=='label':
            guide=child.get_first_child(); slot=guide.get_next_sibling(); toggle=slot.get_first_child()
            def update_tree_cell(*_):
                tree=not pinned and self.mode.get_selected()==TREE
                branch=row.branch if tree else ''
                guide.set_width_chars(min(len(branch),24))
                guide.set_text(branch); guide.set_visible(bool(branch)); slot.set_visible(tree)
                toggle.set_visible(tree and bool(row.disclosure))
                if tree and row.disclosure:
                    expanded=row.disclosure=='pan-down-symbolic'
                    action='Collapse branch' if expanded else 'Expand branch'
                    toggle.set_icon_name(row.disclosure); toggle.set_tooltip_text(action)
                    toggle.update_property([Gtk.AccessibleProperty.LABEL],[action])
                    toggle.update_state([Gtk.AccessibleState.EXPANDED],[expanded])
            handlers.extend(row.connect('notify::'+prop,update_tree_cell) for prop in ('branch','disclosure'))
            update_tree_cell()
        item._row_handler=(row,handlers); changed()
    def unbind_cell(self,factory,item):
        self.bound_cells.pop(id(item),None)
        if hasattr(item,'_row_handler'):
            row,handlers=item._row_handler
            for handler in handlers: row.disconnect(handler)
            del item._row_handler
    def matches(self,data):
        if self.mine.get_active() and data['uid']!=os.getuid(): return False
        if not self.query: return True
        haystack=' '.join([data['label'],data['command'],data['user'],*[str(m['pid']) for m in data['members']]])
        if data.get('vm'): haystack+=' '+data['vm']['name']
        return self.query in haystack.casefold()
    def refilter(self):
        query=self.search.get_text().strip().casefold()
        if query!=self.query:
            self.search_collapsed.clear(); self.query=query
        self.filter.changed(Gtk.FilterChange.DIFFERENT); self.refresh_tree(); self.update_count(); self.selected_changed()
    def update_count(self):
        if not hasattr(self,'count'): return
        shown=self.tree_store if self.mode.get_selected()==TREE else self.filtered
        self.count.set_text(f'{shown.get_n_items()} shown / {len(self.raw)} processes')
    def change_mode(self,*_):
        self.close_context()
        tree=self.mode.get_selected()==TREE
        self.bulk_toggle.set_visible(tree)
        model=self.tree_store if tree else self.sorted
        self.selection.set_model(None)
        self.tree_store.remove_all()
        self.populate()
        self.selection.set_model(model)
    def collapsed_branches(self):
        return self.search_collapsed if self.query else self.collapsed
    def toggle_branch(self,row,expand=None):
        if self.mode.get_selected()!=TREE or row is None or not row.disclosure or not self.tree_store.find(row)[0]: return
        collapsed=self.collapsed_branches(); key=row.payload['key']
        if expand is None: expand=key in collapsed
        if expand: collapsed.discard(key)
        else: collapsed.add(key)
        self.refresh_tree()
    def update_bulk_toggle(self,has_branches,any_expanded):
        label='Collapse all branches' if any_expanded else 'Expand all branches'
        self.bulk_toggle.set_icon_name('go-top-symbolic' if any_expanded else 'go-bottom-symbolic')
        self.bulk_toggle.set_tooltip_text(label)
        self.bulk_toggle.update_property([Gtk.AccessibleProperty.LABEL],[label])
        self.bulk_toggle.set_sensitive(has_branches)
    def projected_tree(self,order,collapsed):
        uid=os.getuid(); mine=self.mine.get_active()
        candidates=(row.payload for row in self.items.values() if not mine or row.payload['uid']==uid)
        return processes.process_tree(candidates,order,self.matches,collapsed)
    def toggle_all_branches(self):
        if self.mode.get_selected()!=TREE: return
        branches={data['key'] for data,_,has_children in self.projected_tree(lambda siblings:siblings,()) if has_children}
        collapsed=self.collapsed_branches()
        if branches - collapsed: collapsed.update(branches)
        else: collapsed.difference_update(branches)
        self.refresh_tree()
    def refresh_tree(self):
        if self.mode.get_selected()!=TREE: return
        sorter=self.view.get_sorter()
        key=cmp_to_key(lambda a,b:int(sorter.compare(self.items[a['key']],self.items[b['key']])))
        collapsed=self.collapsed_branches()
        new=[]; any_expanded=False; has_branches=False
        for data,branch,has_children in self.projected_tree(lambda siblings:sorted(siblings,key=key),collapsed):
            has_branches|=has_children
            any_expanded|=has_children and data['key'] not in collapsed
            row=self.items[data['key']]
            disclosure=('pan-end-symbolic' if data['key'] in collapsed else 'pan-down-symbolic') if has_children else ''
            if row.branch!=branch: row.branch=branch
            if row.disclosure!=disclosure: row.disclosure=disclosure
            new.append(row)
        # Replace only the changed span, in one notification so GTK can keep
        # the selected object even if it moves to a different parent or index.
        old=list(self.tree_store)
        start=0; end=len(old); new_end=len(new)
        while start<min(end,new_end) and old[start] is new[start]: start+=1
        while end>start and new_end>start and old[end-1] is new[new_end-1]:
            end-=1; new_end-=1
        if end>start or new_end>start: self.tree_store.splice(start,end-start,new[start:new_end])
        self.update_bulk_toggle(has_branches,any_expanded); self.update_count()
    def populate(self):
        was_at_top=self.scroller.get_vadjustment().get_value()<=1
        if self.collapsed or self.search_collapsed:
            live={data['key'] for data in self.raw}
            self.collapsed.intersection_update(live); self.search_collapsed.intersection_update(live)
        rows=processes.group_applications(self.raw) if self.mode.get_selected()==GROUPED else self.raw
        incoming={data['key']:data for data in rows}
        # Preserve object identities: sorting must not silently change which
        # task the user selected when another process becomes the CPU leader.
        for index in range(self.store.get_n_items()-1,-1,-1):
            row=self.store.get_item(index)
            if row.payload['key'] not in incoming: self.store.remove(index); self.items.pop(row.payload['key'],None)
        for key,data in incoming.items():
            if key in self.items:
                row=self.items[key]
                if row.payload!=data: row.payload=data
            else:
                row=Row(payload=data); self.items[key]=row; self.store.append(row)
        if self.query or self.mine.get_active(): self.filter.changed(Gtk.FilterChange.DIFFERENT)
        self.pinned_view.set_visible(self.pinned_model.get_n_items()>0)
        self.view.get_sorter().changed(Gtk.SorterChange.DIFFERENT)
        # GTK anchors the first visible *object* across reorders, which can
        # otherwise strand the initial view among idle tasks after warm-up.
        if was_at_top: GLib.idle_add(self.scroll_top)
        self.update_count(); self.selected_changed()
    def selected_changed(self):
        row=self.selected_row()
        vm=row.payload.get('vm') if row else None
        managed=bool(vm and self.vm_panel)
        enabled=self.data_fresh and not self.stopping and row is not None and (managed and self.vm_panel.allow_actions and vm['id'] not in self.vm_panel.stopping or not managed and processes.can_terminate(row.payload['members']))
        self.end.set_label('Shut down VM…' if managed else 'End task…'); self.force.set_label('Force stop VM…' if managed else 'Force stop…')
        self.end.set_sensitive(enabled); self.force.set_sensitive(enabled)
        if row is None:
            self.selected.set_text('Select a task to inspect it or stop it. Click column headings to sort.'); self.details.set_text(''); return
        data=row.payload
        self.selected.set_text(data['label']+f" · {data['count']} process(es) · {data['user']} · PID {data['pid']}"+(' · Read-only / refresh required' if not enabled else ''))
        if managed:
            self.selected.set_text(vm['label']+' · Docker: '+vm['name']+' · '+('VM stop in progress… this can take up to two minutes.' if vm['id'] in self.vm_panel.stopping else 'Shut down or force stop through its manager, even though QEMU runs as root.'))
        pids=', '.join(str(m['pid']) for m in data['members'])
        cpu='sampling…' if data['cpu'] is None else f"{data['cpu']:.1f}% of all CPUs / {data['core_cpu']:.1f}% of one CPU core"
        software='\nSwiftShader software rendering detected: graphics work can consume significant CPU.' if 'swiftshader' in data['command'].lower() or any('swiftshader' in m['command'].lower() for m in data['members']) else ''
        self.details.set_text(f"CPU: {cpu} · Threads: {data['threads']} · State: {data['state']}\nPIDs: {pids}\nExecutable: {data['exe'] or 'unavailable'}\nCommand: {data['command']}"+software+'\nRSS includes shared pages. Disk counters exclude cached reads. Per-process network/GPU usage is not available. Command lines may contain secrets; all telemetry stays local.')
    def update(self,s,old):
        elapsed=s['time']-old['time'] if old else 0
        self.raw=processes.metrics(s['processes'],old['processes'] if old else {},elapsed)
        managed={(vm['pid'],vm['start']):vm for vm in s.get('vms',[]) if vm.get('manager') and not vm.get('error')}
        for row in self.raw:
            vm=managed.get(row['key'])
            if vm: row['vm']=vm; row['label']=vm['label']
        self.populate()
        cpu=None
        if old:
            total=sum(s['cpu'])-sum(old['cpu']); idle=sum(s['cpu'][3:5])-sum(old['cpu'][3:5])
            if total>0: cpu=max(0,min(100,(1-idle/total)*100))
        memory=s['memory']; used=memory['MemTotal']-memory['MemAvailable']; mem_percent=used/memory['MemTotal']*100
        self.cards['cpu'].update(f'{cpu:.0f}%' if cpu is not None else '—',f'{os.cpu_count() or 1} logical CPUs',cpu/100 if cpu is not None else None)
        self.cards['memory'].update(f'{mem_percent:.0f}%',size(used)+' / '+size(memory['MemTotal']),mem_percent/100)
        devices=s.get('gpus',[]); readable=[item for item in devices if item['usage'] is not None]
        busiest=max(readable,key=lambda item:item['usage'],default=None)
        self.cards['gpu'].update(f"{busiest['usage']:.0f}%" if busiest else '—',busiest['name'] if busiest else 'Open GPU details',busiest['usage']/100 if busiest else None)
        self.cards['gpu'].set_tooltip_text('\n'.join(item['name']+': '+(f"{item['usage']:.0f}%" if item['usage'] is not None else 'unavailable') for item in devices)+'\nClick for per-GPU graphs, VRAM, power and temperature.')
        disk=0
        if old and elapsed>0:
            for name,counters in s['disks'].items():
                if name in old['disks']: disk+=sum(max(0,a-b) for a,b in zip(counters,old['disks'][name]))/elapsed
        self.cards['disk'].update(size(disk)+'/s' if old else '—','Read + write · physical disks')
        temp=max((value for _,value in s['temps']),default=None)
        self.cards['temperature'].update(f'{temp:.0f} °C' if temp is not None else '—','Hottest system sensor' if temp is not None else 'No readable sensors')
        apps=processes.group_applications(self.raw)
        top_cpu=max(apps,key=lambda item:item['cpu'] or 0,default=None)
        top_memory=max(apps,key=lambda item:item['memory'],default=None)
        issues=[]
        if temp is not None and temp>=80: issues.append(f'High temperature: {temp:.0f} °C')
        if top_cpu and top_cpu['cpu'] is not None: issues.append(f"Top CPU: {top_cpu['label']} ({top_cpu['cpu']:.1f}% of all cores)")
        if top_memory: issues.append(f"Top memory: {top_memory['label']} ({size(top_memory['memory'])})")
        swap=memory['SwapTotal']-memory['SwapFree']
        if swap: issues.append(f'Swap in use: {size(swap)} (not proof of active swapping)')
        self.alert.set_text('  •  '.join(issues) or 'Sampling tasks…')
    def confirm(self,force,pause=None):
        if self.closed or self.stopping or not self.data_fresh: return
        row=self.selected_row()
        if row is None: return
        if pause is None and row.payload.get('vm') and self.vm_panel:
            self.vm_panel.confirm(row.payload['vm'],force); return
        if not processes.can_terminate(row.payload['members']): return
        data=row.payload; targets=[dict(member) for member in data['members']]
        action='Force stop' if force else 'End task'
        warning=('SIGKILL stops immediately without saving. Unsaved work may be lost.' if force else 'SIGTERM requests termination; it does not guarantee the application saves your work.')
        if pause is not None:
            action='Pause' if pause else 'Resume'
            warning='SIGSTOP suspends execution; held locks and resources remain allocated. Pausing desktop/session tasks can freeze your session. Resume sends SIGCONT.'
        warning+=f"\nThis targets {len(targets)} currently listed process(es) belonging to {data['user']}. PID {data['pid']}. Desktop/session tasks may log you out. Services may restart automatically. No administrator privileges will be requested."
        dialog=Gtk.MessageDialog(transient_for=self.window,modal=True,buttons=Gtk.ButtonsType.NONE,text=action+' '+data['label']+'?',secondary_text=warning)
        dialog.add_button('Cancel',Gtk.ResponseType.CANCEL)
        confirm=dialog.add_button(action,Gtk.ResponseType.OK); confirm.add_css_class('destructive-action')
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        def response(dialog,code):
            dialog.destroy()
            if code!=Gtk.ResponseType.OK: return
            # Sampling uses window.job too. Signal independently so a live
            # refresh never drops a user's confirmed termination request.
            import threading
            self.stopping=True; self.end.set_sensitive(False); self.force.set_sensitive(False)
            def work():
                try: report=processes.terminate(targets,force,pause=pause)
                except Exception as error: report='Not stopped: '+str(error)
                def finished():
                    self.stopping=False
                    if self.closed: return False
                    result=Gtk.MessageDialog(transient_for=self.window,modal=True,buttons=Gtk.ButtonsType.OK,text=report)
                    result.connect('response',lambda dialog,_:dialog.destroy()); result.present()
                    self.selected_changed(); return False
                GLib.idle_add(finished)
            threading.Thread(target=work,daemon=True).start()
        dialog.connect('response',response); dialog.present()
