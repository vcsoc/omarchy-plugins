"""Visual Omarchy theme gallery with previews and explicit apply/rollback."""
import hashlib
import re
import tomllib
from ui import *
import gi
gi.require_version('GdkPixbuf','2.0')
from gi.repository import GdkPixbuf


DEFAULTS={'background':'#18202d','foreground':'#dce5f3','accent':'#7aa2f7',
          'dark_background':'#101722','muted':'#64748b','red':'#ef7183','green':'#8acb9c','yellow':'#eacb79','blue':'#7aa2f7','magenta':'#be9cf2','cyan':'#74c7cf'}


def theme_slug(name): return name.lower().replace(' ','-')


def theme_directory(name): return Path(run('omarchy','theme','dir',theme_slug(name)))


def palette(name):
    directory=theme_directory(name)
    stock=Path(os.environ.get('OMARCHY_PATH','/usr/share/omarchy'))/'themes'/theme_slug(name)
    colors={}
    for base in dict.fromkeys([stock,directory]):
        path=base/'colors.toml'
        if path.exists(): colors.update(tomllib.loads(path.read_text()))
    if not colors: raise ValueError('No colors.toml found for '+name)
    return colors


def safe_color(value,fallback):
    return value if isinstance(value,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',value) else fallback


def preview_assets(name):
    directory=theme_directory(name)
    stock=Path(os.environ.get('OMARCHY_PATH','/usr/share/omarchy'))/'themes'/theme_slug(name)
    bases=list(dict.fromkeys([directory,stock]))
    preview=next((base/'preview.png' for base in bases if (base/'preview.png').is_file()),None)
    user=Path(os.environ.get('XDG_CONFIG_HOME',Path.home()/'.config'))/'omarchy/backgrounds'/theme_slug(name)
    backgrounds=[]
    for folder in [user,*[base/'backgrounds' for base in bases]]:
        if folder.is_dir(): backgrounds.extend(p for p in sorted(folder.iterdir()) if p.is_file() and p.suffix.lower() in ('.png','.jpg','.jpeg','.webp'))
    return preview,list(dict.fromkeys(backgrounds))


def image(path,width,height):
    if not path: return None
    try: return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path),width,height,True)
    except GLib.Error: return None


def catalog():
    current=run('omarchy','theme','current'); names=run('omarchy','theme','list').splitlines()
    themes=[]
    for name in names:
        name=name.strip()
        if not name: continue
        try:
            colors=palette(name); preview,backgrounds=preview_assets(name)
            thumb=image(preview or (backgrounds[0] if backgrounds else None),280,158)
            themes.append({'name':name,'colors':colors,'preview':preview,'backgrounds':backgrounds,'thumb':thumb,'error':None})
        except Exception as error:
            themes.append({'name':name,'colors':{},'preview':None,'backgrounds':[],'thumb':None,'error':str(error)})
    return current,themes


def picture(pixbuf):
    widget=Gtk.Picture(can_shrink=True)
    if pixbuf: widget.set_paintable(Gdk.Texture.new_for_pixbuf(pixbuf))
    return widget


def css_for_theme(theme):
    colors={key:safe_color(theme['colors'].get(key),fallback) for key,fallback in DEFAULTS.items()}
    ident='tw-'+hashlib.sha256(theme['name'].encode()).hexdigest()[:12]
    rules=f'.{ident} {{ background-color: {colors["background"]}; color: {colors["foreground"]}; }}\n'
    rules+=f'.{ident} .tw-window {{ background-color: {colors["background"]}; color: {colors["foreground"]}; border: 2px solid {colors["accent"]}; border-radius: 9px; padding: 14px; }}\n'
    rules+=f'.{ident} .tw-topbar {{ background-color: {colors["dark_background"]}; color: {colors["foreground"]}; padding: 7px; }}\n'
    for key,color in colors.items(): rules+=f'.{ident} .tw-{key} {{ color: {color}; }}\n'
    return ident,rules


def build(w):
    w.set_default_size(1280,860)
    path=state_dir('theme-workshop')/'previous.json'
    state={'current':'','themes':[],'selected':None,'providers':[],'cards':[],'background':0,'selection':0}
    css=Gtk.CssProvider(); css.load_from_data(b'''
      .tw-root { background: #101724; color: #e4ebf7; }
      .tw-muted { color: #9baec9; font-size: 12px; }
      .tw-title { font-size: 26px; font-weight: bold; }
      .tw-card { background: #1b2638; border: 2px solid #2b3a51; border-radius: 12px; padding: 8px; }
      .tw-card:hover { border-color: #7994b9; }
      .tw-card-selected { border-color: #75b5ff; background: #243953; }
      .tw-current { border-radius: 999px; background: #174d35; color: #c5f5d7; padding: 3px 8px; font-size: 10px; }
      .tw-apply { background: #336ad1; color: white; font-weight: bold; padding: 10px 20px; border-radius: 10px; }
      .tw-preview { background: #172131; border: 1px solid #33445e; border-radius: 12px; padding: 10px; }
    '''); Gtk.StyleContext.add_provider_for_display(w.get_display(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    w.add_css_class('tw-root')
    # Replace the generic utility layout with a gallery/detail workspace.
    while w.box.get_first_child(): w.box.remove(w.box.get_first_child())
    header=Gtk.Box(spacing=12); w.box.append(header)
    title=Gtk.Label(label='Theme Workshop',xalign=0,hexpand=True); title.add_css_class('tw-title'); header.append(title)
    current=Gtk.Label(label='Reading installed themes…'); current.add_css_class('tw-muted'); header.append(current)
    w.message=Gtk.Label(xalign=0,wrap=True); w.message.add_css_class('tw-muted'); w.box.append(w.message)
    split=Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL,wide_handle=True,vexpand=True); split.set_position(530); w.box.append(split)
    gallery=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10); gallery.set_size_request(360,-1)
    split.set_start_child(gallery); split.set_resize_start_child(True); split.set_shrink_start_child(False)
    search=Gtk.SearchEntry(placeholder_text='Search themes…'); gallery.append(search)
    flow=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,homogeneous=True,row_spacing=10,column_spacing=10,min_children_per_line=1,max_children_per_line=2)
    scroll=Gtk.ScrolledWindow(vexpand=True); scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC); scroll.set_child(flow); gallery.append(scroll)
    count=Gtk.Label(xalign=0); count.add_css_class('tw-muted'); gallery.append(count)
    detail=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12)
    for side in ('start','top','end','bottom'): getattr(detail,'set_margin_'+side)(12)
    detail_scroll=Gtk.ScrolledWindow(); detail_scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC); detail_scroll.set_child(detail)
    split.set_end_child(detail_scroll); split.set_shrink_end_child(False)
    detail.set_size_request(480,-1)
    name_label=Gtk.Label(label='Select a theme',xalign=0); name_label.add_css_class('tw-title'); detail.append(name_label)
    mode_label=Gtk.Label(xalign=0); mode_label.add_css_class('tw-muted'); detail.append(mode_label)
    preview_frame=Gtk.AspectFrame(ratio=16/9,obey_child=False); preview_frame.add_css_class('tw-preview'); detail.append(preview_frame)
    preview_caption=Gtk.Label(xalign=0,wrap=True); preview_caption.add_css_class('tw-muted'); detail.append(preview_caption)
    mock=Gtk.CheckButton(label='Show palette & wallpaper mock-up'); detail.append(mock)
    wallpaper_row=Gtk.Box(spacing=8); detail.append(wallpaper_row)
    wallpaper_label=Gtk.Label(xalign=0,hexpand=True,ellipsize=3); wallpaper_row.append(wallpaper_label)
    swatches=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,max_children_per_line=6,min_children_per_line=3,homogeneous=True,row_spacing=8,column_spacing=8); detail.append(swatches)
    actions=Gtk.Box(spacing=8); detail.append(actions)
    apply_button=w.button('Apply selected theme…',lambda:confirm_apply(),actions); apply_button.add_css_class('tw-apply'); apply_button.set_sensitive(False)
    w.button('Restore previous theme…',lambda:confirm_rollback(),actions)
    # Keep the primary action above the preview, not buried beneath swatches.
    detail.remove(actions); detail.insert_child_after(actions,mode_label)
    w.button('Refresh',lambda:refresh(),header)
    explanation=Gtk.Label(label='Previewing does not change your desktop. Apply requires confirmation; the previous theme is saved for rollback.',xalign=0,wrap=True)
    explanation.add_css_class('tw-muted'); detail.append(explanation)

    def mockup(theme,bg):
        ident,_=css_for_theme(theme)
        overlay=Gtk.Overlay(); overlay.add_css_class(ident)
        overlay.set_child(picture(bg))
        desktop=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=18)
        desktop.set_margin_bottom(18); desktop.set_margin_start(10); desktop.set_margin_end(10)
        bar=Gtk.Label(label='◉   1  2  3                 Sunday 10:24                 ◌  ◒  ▰')
        bar.add_css_class('tw-topbar'); desktop.append(bar)
        windows=Gtk.Box(spacing=10,homogeneous=True,vexpand=True); desktop.append(windows)
        terminal=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=9,valign=Gtk.Align.CENTER)
        terminal.add_css_class('tw-window'); windows.append(terminal)
        for text,role in [('Terminal','accent'),('~/projects  $ git status','foreground'),('On branch main','green'),('3 files ready to commit','yellow'),('$ █','cyan')]:
            label=Gtk.Label(label=text,xalign=0,wrap=True); label.add_css_class('tw-'+role); terminal.append(label)
        files=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10,valign=Gtk.Align.CENTER)
        files.add_css_class('tw-window'); windows.append(files)
        for text,role in [('Files','accent'),('⌂  Home','foreground'),('▣  Projects','blue'),('▧  Pictures','magenta'),('↓  Downloads','muted')]:
            label=Gtk.Label(label=text,xalign=0); label.add_css_class('tw-'+role); files.append(label)
        overlay.add_overlay(desktop)
        return overlay

    def show_preview():
        theme=state['selected']
        if not theme: return
        state['selection']+=1; token=state['selection']
        use_mock=mock.get_active() or not theme['preview']
        backgrounds=theme['backgrounds']
        bg=backgrounds[state['background']%len(backgrounds)] if backgrounds else None
        preview_caption.set_text('Illustrative desktop using the actual palette and wallpaper; window placement and fonts may differ.' if use_mock else 'Theme-provided screenshot. Actual applications and custom overrides may differ.')
        wallpaper_label.set_text(bg.name if bg else 'No bundled wallpaper')
        wallpaper_row.set_visible(use_mock)
        source=bg if use_mock else theme['preview']
        # Decode larger images off the UI thread. Selection tokens prevent a
        # slow decode from replacing a newer theme selection.
        import threading
        def decode():
            pixbuf=image(source,1100,620)
            def finish():
                if token!=state['selection']: return False
                if not pixbuf and not use_mock:
                    preview_frame.set_child(mockup(theme,None)); preview_caption.set_text('Preview image unavailable; showing a palette mock-up.')
                else: preview_frame.set_child(mockup(theme,pixbuf) if use_mock else picture(pixbuf))
                return False
            GLib.idle_add(finish)
        threading.Thread(target=decode,daemon=True).start()

    def next_wallpaper(): state['background']+=1; show_preview()
    w.button('Next wallpaper',next_wallpaper,wallpaper_row)
    mock.connect('toggled',lambda _:show_preview())
    def select(theme):
        state['selected']=theme; state['background']=0
        name_label.set_text(theme['name'])
        active=theme_slug(theme['name'])==theme_slug(state['current'])
        mode_label.set_text(('Currently applied · ' if active else '')+str(theme['colors'].get('mode','Custom palette')).title())
        apply_button.set_label('Currently applied' if active else 'Apply '+theme['name']+'…')
        apply_button.set_sensitive(not active and not theme['error'])
        for button,item in state['cards']:
            if item is theme: button.add_css_class('tw-card-selected')
            else: button.remove_css_class('tw-card-selected')
        while swatches.get_first_child(): swatches.remove(swatches.get_first_child())
        for role in ('background','foreground','accent','red','green','yellow','blue','magenta','cyan'):
            value=safe_color(theme['colors'].get(role),DEFAULTS.get(role,'#808080'))
            box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3)
            rgba=Gdk.RGBA(); rgba.parse(value)
            color=Gtk.ColorButton(rgba=rgba); color.set_sensitive(False); color.set_tooltip_text(role+' '+value)
            box.append(color); box.append(Gtk.Label(label=role)); box.append(Gtk.Label(label=value)); swatches.insert(box,-1)
        w.message.set_text(theme['error'] or 'Preview only — no settings have changed.')
        show_preview()
    def filter_cards(*_):
        term=search.get_text().casefold().strip(); shown=0
        for button,theme in state['cards']:
            match=term in theme['name'].casefold(); button.get_parent().set_visible(match); shown+=match
        count.set_text(f'{shown} of {len(state["themes"])} installed themes')
    search.connect('search-changed',filter_cards)
    def render(data):
        state['current'],state['themes']=data
        current.set_text('Active: '+state['current'])
        previous_name=state['selected']['name'] if state['selected'] else state['current']
        for provider in state['providers']: Gtk.StyleContext.remove_provider_for_display(w.get_display(),provider)
        state['providers'].clear(); state['cards'].clear()
        while flow.get_first_child(): flow.remove(flow.get_first_child())
        for theme in state['themes']:
            _,rules=css_for_theme(theme)
            provider=Gtk.CssProvider(); provider.load_from_data(rules.encode()); state['providers'].append(provider)
            Gtk.StyleContext.add_provider_for_display(w.get_display(),provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            button=Gtk.Button(); button.add_css_class('tw-card')
            box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
            frame=Gtk.AspectFrame(ratio=16/9,obey_child=False); frame.set_size_request(200,112)
            frame.set_child(picture(theme['thumb']) if theme['thumb'] else Gtk.Label(label='Palette preview'))
            box.append(frame)
            label=Gtk.Label(label=theme['name'],xalign=0,ellipsize=3); box.append(label)
            if theme_slug(theme['name'])==theme_slug(state['current']):
                badge=Gtk.Label(label='CURRENT',halign=Gtk.Align.START); badge.add_css_class('tw-current'); box.append(badge)
            button.set_child(box); button.connect('clicked',lambda _,theme=theme:select(theme)); flow.insert(button,-1)
            state['cards'].append((button,theme))
        filter_cards()
        target=next((theme for theme in state['themes'] if theme_slug(theme['name'])==theme_slug(previous_name)),state['themes'][0] if state['themes'] else None)
        if target: select(target)
        else: w.message.set_text('No installed themes found.')
    def refresh(): w.job(catalog,render)
    def confirm_apply():
        theme=state['selected']
        if not theme or theme['error']: return
        name=theme['name']
        dialog=Gtk.MessageDialog(transient_for=w,modal=True,buttons=Gtk.ButtonsType.OK_CANCEL,text='Apply '+name+'?',secondary_text='This changes the desktop theme and themed applications. Your previous theme will be saved for rollback. Preview wallpaper selection does not change your saved wallpaper.')
        def response(dialog,response):
            dialog.destroy()
            if response!=Gtk.ResponseType.OK: return
            def apply():
                previous=run('omarchy','theme','current'); save(path,{'theme':previous})
                return run('omarchy','theme','set',name)
            w.job(apply,lambda _:refresh())
        dialog.connect('response',response); dialog.present()
    def confirm_rollback():
        previous=load(path,{}).get('theme')
        if not previous: raise ValueError('No previous theme saved by Theme Workshop.')
        dialog=Gtk.MessageDialog(transient_for=w,modal=True,buttons=Gtk.ButtonsType.OK_CANCEL,text='Restore '+previous+'?',secondary_text='This reapplies your previous theme using Omarchy.')
        def response(dialog,response):
            dialog.destroy()
            if response==Gtk.ResponseType.OK: w.job(lambda:run('omarchy','theme','set',previous),lambda _:refresh())
        dialog.connect('response',response); dialog.present()
    def close(_): state['selection']+=1; return False
    w.connect('close-request',close)
    refresh()

if __name__=='__main__': launch('theme-workshop','Theme Workshop',build)
