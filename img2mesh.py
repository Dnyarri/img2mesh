#!/usr/bin/env python3

"""
========
IMG2MESH
========

Program for conversion of image heightfield
to triangle 3D-mesh in various formats.

History
-------

2.13.13.2   Previous version of img2mesh GUI replaced with completely new
joint (PyPNG, PyPNM) ➔ (list2pov, list2obj, list2stl, list2dxf)
program with the same name. Versioning is
MAINVERSION.MONTH_since_beginning_of_2024.DAY.subversion

3.14.16.1   list2mesh components upgraded to version 3 with improved geometry.

3.16.20.20  New minimalistic menu-based GUI.

3.21.19.19  GUI changed to add threshold input for new Geometry №3+.

3.23.4.23   Validation was inevitably added to threshold input.

4.32.28.18  Absolutely new version of img2mesh GUI with threshold mask preview.

4.36.1.1    Multithreading added to mask preview generation, allowing real time
preview for bigger images.

----
Main site: `The Toad's Slimy Mudhole`_

.. _The Toad's Slimy Mudhole: https://dnyarri.github.io

`img2mesh`_ explanations and illustrations page.

.. _img2mesh: https://dnyarri.github.io/img2mesh.html

img2mesh Git repositories: `img2mesh@Github`_, `img2mesh@Gitflic`_.

.. _img2mesh@Github: https://github.com/Dnyarri/img2mesh

.. _img2mesh@Gitflic: https://gitflic.ru/project/dnyarri/img2mesh

"""

__author__ = 'Ilya Razmanov'
__copyright__ = '(c) 2026 Ilya Razmanov'
__credits__ = 'Ilya Razmanov'
__license__ = 'unlicense'
__version__ = '4.36.1.1'  # 1 Dec 2026
__maintainer__ = 'Ilya Razmanov'
__email__ = 'ilyarazmanov@gmail.com'
__status__ = 'Production'

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from time import ctime  # Used to show file info only
from tkinter import BooleanVar, Button, Canvas, Checkbutton, DoubleVar, Frame, Label, Menu, Menubutton, PhotoImage, Spinbox, TclError, Tk
from tkinter.filedialog import askopenfilename, asksaveasfilename
from tkinter.messagebox import showinfo

from list2mesh import list2dxf, list2obj, list2pov, list2stl
from pypng import png2list
from pypnm import list2bin, pnm2list


def DisMiss(event=None) -> None:
    """Kill dialog and continue."""

    sortir.destroy()


def ShowMenu(event) -> None:
    """Pop menu up (or sort of drop it down)."""

    menu_file.post(event.x_root, event.y_root)


def ShowInfo(event=None) -> None:
    """Show image information."""

    file_size = Path(sourcefilename).stat().st_size
    file_size_str = f'{file_size / 1048576:.2f} Mb' if (file_size > 1048576) else f'{file_size / 1024:.2f} Kb' if (file_size > 1024) else f'{file_size} bytes'
    showinfo(
        title='Image information',
        message=f'File properties:\nLocation: {sourcefilename}\nSize: {file_size_str}\nLast modified: {ctime(Path(sourcefilename).stat().st_mtime)}',
        detail=f'Image properties, as represented internally:\nWidth: {X} px\nHeight: {Y} px\nChannels: {Z} channel{"s" if Z > 1 else ""}\nColor depth: {maxcolors + 1} gradations/channel',
    )


def ShowHelp(event=None) -> None:
    """Show some help info."""

    showinfo(
        title=f'{product_name.upper()} quick help',
        message=f'{product_name.upper()} {__version__} is a program for conversion of image heightfield (PNG, PGM or PPM) to triangle 3D-mesh in various formats.\nMain GUI functions are listed below:',
        detail=help_str,
    )


def UINormal() -> None:
    """Normal UI state, buttons enabled."""

    for widget in frame_top.winfo_children():
        if widget.winfo_class() in ('Label', 'Button', 'Spinbox', 'Checkbutton'):
            widget['state'] = 'normal'
        if widget.winfo_class() == 'Button':
            widget['cursor'] = 'hand2'
        if widget.winfo_class() in ('Label',):
            widget['cursor'] = 'arrow'
    info_string.config(text=info_normal['txt'], foreground=info_normal['fg'], background=info_normal['bg'])
    sortir.update()


def UIBusy() -> None:
    """Busy UI state, buttons disabled."""

    for widget in frame_top.winfo_children():
        if widget.winfo_class() in ('Label', 'Button', 'Spinbox', 'Checkbutton'):
            widget['state'] = 'disabled'
        if widget.winfo_class() == 'Button':
            widget['cursor'] = 'arrow'
    info_string.config(text=info_busy['txt'], foreground=info_busy['fg'], background=info_busy['bg'])
    sortir.update()


def UIFit() -> None:
    """Readopting 'sortir.minsize' to fit the screen."""

    sortir.update()
    fit_width, fit_height = (
        min(sortir.winfo_reqwidth(), 9 * sortir.winfo_screenwidth() // 10),
        min(sortir.winfo_reqheight(), 9 * sortir.winfo_screenheight() // 10),
    )
    sortir.minsize(fit_width, fit_height)


def canvasCoord(event):
    """Marking 'canvas' click pont for further dragging."""

    canvas.scan_mark(event.x, event.y)


def canvasDrag(event):
    """Dragging 'canvas' Canvas."""

    canvas.scan_dragto(
        event.x,
        event.y,
        gain=1,
    )
    canvas['cursor'] = 'fleur'
    ShowPreview(preview_src, 'Source')


def ShowPreview(preview_choice: PhotoImage, caption: str) -> None:
    """Show 'preview_choice' PhotoImage, trying to fit 'canvas' to screen."""

    global preview

    preview = preview_choice

    if zoom_factor > 0:
        preview = preview.zoom(zoom_factor + 1)
        label_zoom['text'] = f'{caption} {zoom_factor + 1}:1'
    elif zoom_factor < 0:
        preview = preview.subsample(1 - zoom_factor)
        label_zoom['text'] = f'{caption} 1:{1 - zoom_factor}'
    else:
        label_zoom['text'] = f'{caption} 1:1'

    # ↓ Sizes of preview to fit the screen
    zanyato.config(
        image=preview,
        relief='flat',
        borderwidth=0,
    )
    preview_width, preview_height = (
        min(preview.width(), 8 * sortir.winfo_screenwidth() // 10),
        min(preview.height(), (8 * sortir.winfo_screenheight() // 10) - frame_top.winfo_height() - info_string.winfo_height() - frame_zoom.winfo_height()),
    )
    canvas.config(
        width=preview_width,
        height=preview_height,  # Note that 'scrollregion' may be bigger than canvas!
        scrollregion=(0, 0, preview.width(), preview.height()),
        cursor='arrow',
    )
    canvas.itemconfig(  # configuring 'zanyato' size in a normal way doesn't work on canvas
        zanyato_,
        width=preview.width(),
        height=preview.height(),
    )


def SwitchView(event=None) -> None:
    """Switch preview between preview_src and preview_filtered."""

    global view_src

    view_src = not view_src
    if view_src:
        ShowPreview(preview_src, 'Source')
    else:
        ShowPreview(preview_filtered, 'Mask')


def zoomIn(event=None) -> None:
    """Zoom preview in."""

    global zoom_factor

    zoom_factor = min(zoom_factor + 1, maxizoom)

    if view_src:
        ShowPreview(preview_src, 'Source')
    else:
        ShowPreview(preview_filtered, 'Mask')

    # ↓ Reenabling +/- buttons
    butt_minus.config(state='normal', cursor='hand2')
    if zoom_factor == maxizoom:
        butt_plus.config(state='disabled', cursor='arrow')
    else:
        butt_plus.config(state='normal', cursor='hand2')
    UIFit()
    sortir.update()


def zoomOut(event=None) -> None:
    """Zoom preview out."""

    global zoom_factor

    zoom_factor = max(zoom_factor - 1, minizoom)

    if view_src:
        ShowPreview(preview_src, 'Source')
    else:
        ShowPreview(preview_filtered, 'Mask')

    # ↓ Reenabling +/- buttons
    butt_plus.config(state='normal', cursor='hand2')
    if zoom_factor == minizoom:
        butt_minus.config(state='disabled', cursor='arrow')
    else:
        butt_minus.config(state='normal', cursor='hand2')
    UIFit()
    sortir.update()


def zoomOne(event=None) -> None:
    """Zoom 1:1."""

    global zoom_factor

    zoom_factor = 0

    if view_src:
        ShowPreview(preview_src, 'Source')
    else:
        ShowPreview(preview_filtered, 'Mask')

    # ↓ Reenabling +/- buttons
    butt_plus.config(state='normal', cursor='hand2')
    butt_minus.config(state='normal', cursor='hand2')
    UIFit()
    sortir.update()


def zoomWheel(event) -> None:
    """zoomIn or zoomOut by mouse wheel."""

    if event.widget not in transparent_controls:
        if event.delta < 0:
            zoomOut()
        if event.delta > 0:
            zoomIn()


def incWheel(event) -> None:
    """Increment or decrement entry value by mouse wheel."""

    if event.widget == spin_threshold:
        if event.delta < 0:
            geometry_threshold.set(round(min(1.0, max(0.0, geometry_threshold.get() - threshold_increment)), 3))
        if event.delta > 0:
            geometry_threshold.set(round(min(1.0, max(0.0, geometry_threshold.get() + threshold_increment)), 3))


def UpdateMaskForced(event=None) -> None:
    """Rebuild mask, and show it."""

    global view_src

    UIBusy()
    RunFilter()
    view_src = False
    ShowPreview(preview_filtered, 'Mask')
    UINormal()


def UpdateMask(event=None) -> None:
    """Rebuild mask, and show it only when mask preview is on."""

    if automask.get():
        UIBusy()
        RunFilter()
        if view_src:
            ShowPreview(preview_src, 'Source')
        else:
            ShowPreview(preview_filtered, 'Mask')
        UINormal()


def GetSource(event=None) -> None:
    """Open source image and redefine other controls state."""

    global zoom_factor, view_src, info_normal
    global preview, preview_src  # preview and copy of preview
    global sourcefilename, X, Y, Z, maxcolors, source_image, info
    global global_mask  # mask of float local contrast values, one value per pixel
    global result_image  # deep copy of source_image to avoid cumulative filtering

    # ↓ Intercept TclError caused by "" input before .get() cause it.
    try:
        _ = geometry_threshold.get()
        geometry_threshold.set(float(_))  # removes "-0", "00" etc.
    except TclError:
        geometry_threshold.set(0)

    old_sourcefilename = sourcefilename  # Temporary saving info in case of "Open.." cancel
    sourcefilename = askopenfilename(
        title='Open image file',
        filetypes=[
            ('Supported formats', '.png .ppm .pgm .pbm .pnm'),
            ('Portable network graphics', '.png'),
            ('Portable any map', '.ppm .pgm .pbm .pnm'),
        ],
    )
    if sourcefilename == '':
        sourcefilename = old_sourcefilename
        return

    # ↓ Next must be set AFTER "sourcefilename", in case of "Open.." cancel
    zoom_factor = 0
    view_src = True

    UIBusy()

    if Path(sourcefilename).suffix.lower() == '.png':
        # ↓ Reading PNG image as list
        X, Y, Z, maxcolors, source_image, info = png2list(sourcefilename)

    elif Path(sourcefilename).suffix.lower() in ('.ppm', '.pgm', '.pbm', '.pnm'):
        # ↓ Reading PNM image as list
        X, Y, Z, maxcolors, source_image = pnm2list(sourcefilename)

    else:
        raise ValueError('Extension not recognized')

    # ↓ Creating deep copy of source 3D list
    #   to avoid accumulating repetitive filtering.
    #   This copy will be further replaced with filtered image.
    result_image = deepcopy(source_image)

    """ ┌───────────────┐
        │ Viewing image │
        └───────────────┘ """
    # ↓ Converting list to bytes of PPM-like structure "preview_data" in memory
    preview_data = list2bin(result_image, maxcolors, show_chessboard=True)
    # ↓ Now generating preview from "preview_data" bytes using Tkinter
    preview = PhotoImage(data=preview_data)
    # ↓ Creating copy of source preview for further
    #   fast switch between source and result.
    preview_src = preview

    """ ┌──────────────────────────────┐
        │ Binding and fiddling with UI │
        └──────────────────────────────┘ """
    # ↓ Binding preview mouse drag
    zanyato.bind('<Motion>', canvasCoord)
    zanyato.bind('<B1-Motion>', canvasDrag)
    zanyato.bind('<ButtonRelease-1>', lambda event: canvas.config(cursor='arrow'))  # cursor back after drag
    # ↓ Binding preview click
    zanyato.bind('<Control-Button-1>', zoomIn)  # Ctrl + left click
    zanyato.bind('<Double-Control-Button-1>', zoomIn)  # Ctrl + left click too fast
    zanyato.bind('<Control-+>', zoomIn)
    zanyato.bind('<Control-=>', zoomIn)
    zanyato.bind('<Alt-Button-1>', zoomOut)  # Alt + left click
    zanyato.bind('<Double-Alt-Button-1>', zoomOut)  # Alt + left click too fast
    zanyato.bind('<Control-minus>', zoomOut)
    zanyato.bind('<Control-Key-1>', zoomOne)
    zanyato.bind('<Control-Alt-Key-0>', zoomOne)
    # ↓ Binding switch on preview click
    zanyato.bind('<Button-1>', SwitchView)
    # zanyato.bind('<ButtonRelease-1>', SwitchView)
    zanyato.bind('<space>', SwitchView)
    zanyato.bind('<q>', SwitchView)
    zanyato.bind('<Q>', SwitchView)
    # ↓ Binding global
    sortir.bind_all('<Return>', UpdateMaskForced)
    sortir.bind_all('<MouseWheel>', zoomWheel)  # Wheel scroll
    sortir.bind_all('<Control-i>', ShowInfo)
    menu_file.entryconfig('Image Info...', state='normal')
    # ↓ Enabling 'Export...'
    menu_file.entryconfig('Export POV-Ray...', state='normal')  # Instead of name numbers from 0 may be used
    menu_file.entryconfig('Export OBJ...', state='normal')
    menu_file.entryconfig('Export DXF...', state='normal')
    menu_file.entryconfig('Export STL...', state='normal')

    # ↓ Enabling zoom buttons
    butt_plus.config(state='normal', cursor='hand2')
    butt_minus.config(state='normal', cursor='hand2')
    # ↓ Adding filename to window title a-la Photoshop
    sortir.title(f'{product_name}: {Path(sourcefilename).name}')
    info_normal = {'txt': f'{Path(sourcefilename).name} X={X} Y={Y} Z={Z} maxcolors={maxcolors}', 'fg': 'grey', 'bg': 'grey90'}
    # ↓ "Filter" mouseover
    butt_filter.bind('<Enter>', lambda event=None: butt_filter.config(foreground=butt['activeforeground'], background=butt['activebackground']))
    butt_filter.bind('<Leave>', lambda event=None: butt_filter.config(foreground=butt['foreground'], background=butt['background']))
    # ↓ Spinbox mouseovers
    spin_threshold.bind('<Enter>', lambda event=None: spin_threshold.config(foreground=butt['activeforeground'], background=butt['activebackground']))
    spin_threshold.bind('<Leave>', lambda event=None: spin_threshold.config(foreground=butt['foreground'], background='white'))
    # ↓ Spinbox scroll
    spin_threshold.unbind('<MouseWheel>')
    spin_threshold.bind('<MouseWheel>', incWheel)

    """ ┌──────────────────────────────┐
        │ Filtering newly loaded image │
        └──────────────────────────────┘ """
    # ↓ Creating float local contrast mask.
    #   Mask depends on source local contrast only and therefore
    #   generated only once upon image load;
    #   threshold criterion is applied to mask later on.
    global_mask = filter(source_image)

    # ↓ Building image, representing local contrast mask with threshold applied.
    RunFilter()

    # ↓ Auto mask update off for big images.
    if X * Y > 512 * 512:
        automask.set(False)
    else:
        automask.set(True)

    # ↓ Calculate zoom factor for ShowPreview below ("Zoom to fit").
    if preview.width() > sortir.winfo_screenwidth() or (128 + preview.height() + frame_top.winfo_reqheight()) > sortir.winfo_screenheight():
        zoom_factor = max(-max(preview.width() // sortir.winfo_screenwidth(), (128 + preview.height() + frame_top.winfo_reqheight() + frame_zoom.winfo_reqheight() + info_string.winfo_reqheight()) // sortir.winfo_screenheight()), minizoom)
    # ↓ Finally the show part
    ShowPreview(preview, 'Source')
    UINormal()
    UIFit()
    sortir.geometry(f'+{(sortir.winfo_screenwidth() - sortir.winfo_reqwidth()) // 2}+64')
    sortir.update()
    zanyato.focus_set()

    # ↓ Spinbox tracing, must be activated only when image is loaded.
    geometry_threshold.trace_add('write', lambda *args: UpdateMask())


def filter(image_in: list[list[list[int]]]) -> list[list[float]]:
    """Calculate local contrast float mask, one float per pixel.

    .. warning:: Internal functions match that of **POV-Ray** export module **ONLY**! Be careful when editing export modules!"""

    def _pixel(x: float, y: float) -> list[float]:
        """Getting whole pixel from image list, force repeat edge
        instead of out of range. Returns list[channel,] for pixel(x, y)."""

        return image_in[min((Y - 1), max(0, int(y)))][min((X - 1), max(0, int(x)))]

    def _src_lum(x: float, y: float) -> float:
        """Returns brightness of pixel(x, y), multiplied by opacity if exists, normalized to 0..1 range."""

        if Z == 1:  # L
            l = _pixel(x, y)[0]
            return l / maxcolors
        if Z == 2:  # LA, multiply L by A. A = 0 is transparent, a = maxcolors is opaque
            l, a = _pixel(x, y)
            la = l * a / maxcolors
            return la / maxcolors
        if Z == 3:  # RGB
            r, g, b = _pixel(x, y)
            l = 0.298936021293775 * r + 0.587043074451121 * g + 0.114020904255103 * b
            return l / maxcolors
        if Z > 3:  # RGBA, multiply calculated L by A.
            r, g, b, a = _pixel(x, y)
            l = 0.298936021293775 * r + 0.587043074451121 * g + 0.114020904255103 * b
            la = l * a / maxcolors
            return la / maxcolors

    # ↓ Now building mask image
    def _row(y):
        row = []
        v1 = v2 = v3 = v4 = 0.0
        for x in range(X):
            if x > 0:
                v1 = v2  # Reusing previous pixel read results
                v4 = v3
                v2 = _src_lum(x + 1, y)
                v3 = _src_lum(x + 1, y + 1)
            else:
                v1 = _src_lum(x, y)  # Current pixel to process and write
                v2 = _src_lum(x + 1, y)  # Then going to neighbours
                v3 = _src_lum(x + 1, y + 1)
                v4 = _src_lum(x, y + 1)
            # ↓ Calculating local contrast as (max - min)
            mask_pixel = max(v1, v2, v3, v4) - min(v1, v2, v3, v4)
            row.append(mask_pixel)
        return row

    with ThreadPoolExecutor() as row_executor:
        merge = row_executor.map(_row, range(Y))
    mask_image = tuple(merge)

    return mask_image


def RunFilter(event=None) -> None:
    """Takes local contrast mask (calculated during image load), and applies threshold criterion to it."""

    global preview_filtered
    global result_image

    # ↓ Intercept TclError caused by "" input before .get() cause it.
    try:
        _ = geometry_threshold.get()
        geometry_threshold.set(float(_))  # removes "-0", "00" etc.
    except TclError:
        geometry_threshold.set(0)

    # ↓ Mask preview color tuples named "returnable_№", where "№" is Geometry №
    threshold = float(geometry_threshold.get())
    if Z == 1 or Z == 3:
        returnable_1 = (maxcolors,) * Z
        returnable_3 = (0,) * Z
    elif Z == 2:
        returnable_1 = (maxcolors,) * Z
        returnable_3 = (0, maxcolors)
    else:
        returnable_1 = (maxcolors,) * 3
        returnable_3 = (0,) * 3

    def _criterion(mask: float):
        """Applies threshold to previously calculated float mask."""
        if mask > threshold:
            return returnable_1
        else:
            return returnable_3

    # ↓ Takes float mask image, applies criterion, and builds viewable int image
    result_image = [[_criterion(global_mask[y][x]) for x in range(X)] for y in range(Y)]

    # ↓ Generate mask preview result
    preview_data = list2bin(result_image, maxcolors, show_chessboard=True)
    preview_filtered = PhotoImage(data=preview_data)
    zanyato.focus_set()  # moving focus to preview


def SaveAsPOV() -> None:
    """Once selected Export POV-Ray."""

    savefilename = asksaveasfilename(
        title='Save POV-Ray file',
        filetypes=[
            ('POV-Ray file', '.pov .inc'),
            ('All Files', '*.*'),
        ],
        defaultextension='.pov',
        initialfile=Path(sourcefilename).stem + '_Mesh.pov',
    )
    if savefilename == '':
        return

    # ↓ Converting list to POV and saving as "savefilename"
    UIBusy()
    list2pov(source_image, maxcolors, savefilename, threshold=float(geometry_threshold.get()))
    UINormal()


def SaveAsOBJ() -> None:
    """Once selected Export OBJ."""

    savefilename = asksaveasfilename(
        title='Save Wavefront OBJ file',
        filetypes=[
            ('Wavefront OBJ', '.obj'),
            ('All Files', '*.*'),
        ],
        defaultextension='.obj',
        initialfile=Path(sourcefilename).stem + '.obj',
    )
    if savefilename == '':
        return

    # ↓ Converting list to OBJ and saving as "savefilename"
    UIBusy()
    list2obj(source_image, maxcolors, savefilename, threshold=float(geometry_threshold.get()))
    UINormal()


def SaveAsSTL() -> None:
    """Once selected Export STL."""

    savefilename = asksaveasfilename(
        title='Save STL file',
        filetypes=[
            ('Stereolithography STL', '.stl'),
            ('All Files', '*.*'),
        ],
        defaultextension='.stl',
        initialfile=Path(sourcefilename).stem + '.stl',
    )
    if savefilename == '':
        return

    # ↓ Converting list to STL and saving as "savefilename"
    UIBusy()
    list2stl(source_image, maxcolors, savefilename, threshold=float(geometry_threshold.get()))
    UINormal()


def SaveAsDXF() -> None:
    """Once selected Export DXF."""

    savefilename = asksaveasfilename(
        title='Save Autodesk DXF file',
        filetypes=[
            ('Autodesk DXF', '.dxf'),
            ('All Files', '*.*'),
        ],
        defaultextension='.dxf',
        initialfile=Path(sourcefilename).stem + '.dxf',
    )
    if savefilename == '':
        return

    # ↓ Converting list to DXF and saving as "savefilename"
    UIBusy()
    list2dxf(source_image, maxcolors, savefilename, threshold=float(geometry_threshold.get()))
    UINormal()


def valiDig(new_value) -> bool:
    """Tries to check whether input is float."""

    try:
        if new_value != '':
            return 0 <= float(new_value) <= 1.0
        else:
            return True
    except ValueError:
        return False


""" ╒══════════════╕
    │ Initializing │
    ╰──────────────╯ """

product_name = 'img2mesh'
"""Program name."""

sourcefilename = ''
"""Name of file to be opened."""

zoom_factor = 0
"""Current zoom. Midpoint value 0 correspond to 1:1 zoom."""

view_src = True
"""Whether source image should be shown rather than the result."""

maxizoom = 4
"""Maximal **[Zoom:1]** for ZoomIn(). Mnemonic: "maxi" means "image look big"."""

minizoom = -4
"""Maximal **[1:Zoom]** for ZoomOut(). Mnemonic: "mini" means "image look small"."""

threshold_increment = 0.001
"""Threshold increment for incWheel() and spinbox arrows."""

some_help = (
    'Preview area:',
    '  <Double click> to open image,',
    '  <Right click> or <Alt+F> for a menu.',
    'With image opened:',
    '  <Ctrl+Click> to zoom in,',
    '  <Alt+Click> to zoom out,',
    '  <Ctrl+1> to zoom 1:1,',
    '  <Mouse wheel> to zoom in/out,',
    '  <Click+drag> to pan preview.\n',
    # '\nUpon opening image, Geometry mask is calculated\nautomatically based on default Threshold value.\n',
    'Upon changing Geometry Threshold:',
    '  <Enter> to rebuild and redisplay Geometry mask',
    '    (white shows Geometry 1 areas,',
    '     black shows Geometry 3 areas).',
    'When mask is built:',
    '  <Click>, <Q> or <Space> to switch source/mask view.',
)
"""Help list(str) to be used for both main window and F1."""
help_str = '\n'.join(some_help)
"""Help str to be used for both main window and F1."""

""" ╔═══════════╗
    ║ Main body ║
    ╚═══════════╝ """
sortir = Tk()
sortir.title(f'{product_name} {__version__}')
# ↓ ICO icon.
#   Tkinter seem to read icon with index=0 and interpolate to unknown size.
icon_path = Path(__file__).resolve().parent / 'vaba.ico'

if icon_path.exists():
    sortir.iconbitmap(icon_path)
else:  # New brighter OYMC alt icon for a new year!
    sortir.iconphoto(True, PhotoImage(data=b'P6\n2 2\n255\n\xff\x7f\x00\xff\xff\x00\xff\x00\xff\x00\xff\xff'))

validate_entry = sortir.register(valiDig)

# ↓ Buttons properties dictionary
butt = {
    'font': ('helvetica', 12),
    'cursor': 'hand2',
    'border': '2',
    'relief': 'groove',
    'overrelief': 'ridge',
    'foreground': 'SystemButtonText',
    'background': 'SystemButtonFace',
    'activeforeground': 'dark blue',
    'activebackground': '#E5F1FB',
}
"""Buttons properties dictionary."""

# ↓ Info statuses dictionaries
info_normal = {'txt': f'{product_name} {__version__}', 'fg': 'grey', 'bg': 'grey90'}
info_busy = {'txt': 'BUSY, PLEASE WAIT', 'fg': 'red', 'bg': 'yellow'}

info_string = Label(
    sortir,
    text=info_normal['txt'],
    font=('courier', 7),
    foreground=info_normal['fg'],
    background=info_normal['bg'],
    relief='groove',
)
"""Info text label below main image, regularly updated."""
info_string.pack(side='bottom', padx=0, pady=(2, 0), fill='both')

""" ┌──────────────────────┐
    │ Top frame (controls) │
    └─────────────────────-┘ """
frame_top = Frame(sortir, borderwidth=2, relief='groove')
"""Frame containing controls."""
frame_top.pack(side='top', anchor='w', pady=(0, 2))

# ↓ File menu
butt_file = Menubutton(
    frame_top,
    text='File...',
    width=8,
    anchor='w',
    font=butt['font'],
    cursor=butt['cursor'],
    relief=butt['relief'],
    activeforeground=butt['activeforeground'],
    activebackground=butt['activebackground'],
    border=butt['border'],
    state='normal',
    indicatoron=False,
)
"""File menu button."""
butt_file.grid(row=0, column=0, rowspan=2, sticky='ns', padx=(0, 16), pady=0)

menu_file = Menu(butt_file, tearoff=False)
"""File menu."""
menu_file.add_command(label='Open...', state='normal', command=GetSource, accelerator='Ctrl+O')
menu_file.add_separator()
menu_file.add_command(label='Export POV-Ray...', state='disabled', command=SaveAsPOV)
menu_file.add_command(label='Export OBJ...', state='disabled', command=SaveAsOBJ)
menu_file.add_command(label='Export DXF...', state='disabled', command=SaveAsDXF)
menu_file.add_command(label='Export STL...', state='disabled', command=SaveAsSTL)
menu_file.add_separator()
menu_file.add_command(label='Image Info...', accelerator='Ctrl+I', state='disabled', command=ShowInfo)
menu_file.add_separator()
menu_file.add_command(label='Help...', accelerator='F1', state='normal', command=ShowHelp)
menu_file.add_separator()
menu_file.add_command(label='Exit', state='normal', command=DisMiss, accelerator='Ctrl+Q')

butt_file['menu'] = menu_file

butt_file.focus_set()  # Setting focus to "File..."

# ↓ Filter section begins
info_threshold = Label(
    frame_top,
    text='Threshold:',
    font=('helvetica', 8),
    justify='left',
    foreground='brown',
    state='disabled',
)
info_threshold.grid(row=0, column=1, rowspan=2, padx=(0, 0), pady=0)

geometry_threshold = DoubleVar(value=0.03)
"""Threshold value."""
spin_threshold = Spinbox(
    frame_top,
    from_=0,
    to=1.0,
    increment=threshold_increment,
    textvariable=geometry_threshold,
    state='disabled',
    width=6,
    font=butt['font'],
    validate='key',
    validatecommand=(validate_entry, '%P'),
)
"""Threshold value control."""
spin_threshold.grid(row=0, column=2, rowspan=2, padx=(0, 16), pady=0)

# ↓ Filter start
butt_name = 'Rebuild mask'
butt_filter = Button(
    frame_top,
    text=butt_name,
    width=len(butt_name) + 2,
    anchor='center',
    font=butt['font'],
    cursor='arrow',
    relief=butt['relief'],
    overrelief=butt['overrelief'],
    activeforeground=butt['activeforeground'],
    activebackground=butt['activebackground'],
    border=butt['border'],
    state='disabled',
    command=UpdateMaskForced,
)
"""Force rebuild and display maskbutton."""
butt_filter.grid(row=0, column=3)

# ↓ Auto mask control
automask = BooleanVar(value=True)
"""Whether mask should be updated in real time."""
check_automask = Checkbutton(
    frame_top,
    text='Auto update',
    font=('helvetica', 9),
    variable=automask,
    onvalue=True,
    offvalue=False,
    state='disabled',
    activeforeground=butt['activeforeground'],
    activebackground=butt['activebackground'],
)
check_automask.grid(row=1, column=3, sticky='ws')
""" ┌──────────────────────────────┐
    │ Center frame (image preview) │
    └─────────────────────────────-┘ """
frame_preview = Frame(sortir, borderwidth=2, relief='groove')
"""Frame containing main label (image preview) and zoom control subframe."""
frame_preview.pack(side='top', anchor='center', expand=True)

canvas = Canvas(
    frame_preview,
    borderwidth=1,
    highlightthickness=1,
    # background='red',  # internal border
    # highlightbackground='green',  # external border
    # highlightcolor='yellow',  # external border with opened image
)
"""Canvas containing preview."""
canvas.pack()

zanyato = Label(
    canvas,
    text=help_str.replace('<', '').replace('>', ''),
    font=('helvetica', 10),
    justify='left',
    padx=24,
    pady=24,
    borderwidth=2,
    background='grey90',
    relief='groove',
)
"""Main label containing canvas containing preview."""
zanyato.pack(side='top')

zanyato_ = canvas.create_window(
    0,
    0,
    window=zanyato,
    width=zanyato.winfo_reqwidth(),
    height=zanyato.winfo_reqheight(),
    anchor='nw',
)
"""Create/config canvas in main label."""

canvas.config(
    width=zanyato.winfo_reqwidth(),
    height=zanyato.winfo_reqheight(),
    scrollregion=(0, 0, zanyato.winfo_reqwidth(), zanyato.winfo_reqheight()),
)

frame_zoom = Frame(frame_preview, borderwidth=2, relief='groove')
"""Zoom control subframe."""
frame_zoom.pack(side='bottom')

butt_plus = Button(frame_zoom, text='+', font=('courier', 8), width=2, cursor='arrow', state='disabled', borderwidth=1, command=zoomIn)
butt_plus.pack(side='left', padx=0, pady=0, fill='both')

butt_minus = Button(frame_zoom, text='-', font=('courier', 8), width=2, cursor='arrow', state='disabled', borderwidth=1, command=zoomOut)
butt_minus.pack(side='right', padx=0, pady=0, fill='both')

label_zoom = Label(frame_zoom, text='Zoom 1:1', font=('courier', 8), state='disabled')
label_zoom.pack(side='left', anchor='n', padx=2, pady=0, fill='both')

# ↓ Spinboxes to be cut off global events and bound to spinbox events
transparent_controls = (spin_threshold,)
"""Controls to be uncontrolled by global events."""

""" ┌─────────────────────────────────────────────┐
    │ Binding everything that does not need image │
    └────────────────────────────────────────────-┘ """
# ↓ "File..." mouseover
butt_file.bind('<Enter>', lambda event=None: butt_file.config(relief=butt['overrelief']))
butt_file.bind('<Leave>', lambda event=None: butt_file.config(relief=butt['relief']))
# ↓ Double-click image area to "Open..."
zanyato.bind('<Double-Button-1>', GetSource)
frame_preview.bind('<Double-Button-1>', GetSource)
# ↓ Whole sortir binding menu, "Open..." and "Exit"
sortir.bind_all('<Button-3>', ShowMenu)
sortir.bind_all('<Alt-f>', ShowMenu)
sortir.bind_all('<F1>', ShowHelp)
sortir.bind_all('<Control-o>', GetSource)
sortir.bind_all('<Control-q>', DisMiss)
sortir.bind_all('<Control-Q>', DisMiss)
sortir.bind_all('<Control-w>', DisMiss)
sortir.bind_all('<Control-W>', DisMiss)

# ↓ Center window horizontally, +64 vertically
sortir.update()
# print(sortir.winfo_width(), sortir.winfo_height())
# ↓ Readopting minsize
UIFit()
# ↓ Setting maxsize to fit 90% of screen
sortir.maxsize(9 * sortir.winfo_screenwidth() // 10, 9 * sortir.winfo_screenheight() // 10)
sortir.geometry(f'+{(sortir.winfo_screenwidth() - sortir.winfo_reqwidth()) // 2}+64')

sortir.mainloop()
