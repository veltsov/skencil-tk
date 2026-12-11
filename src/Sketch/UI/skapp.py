# Sketch - A Python-based interactive drawing program
# Copyright (C) 1997, 1998, 1999, 2000, 2002, 2003, 2004 by Bernhard Herzog
#
# This library is free software; you can redistribute it and/or
# modify it under the terms of the GNU Library General Public
# License as published by the Free Software Foundation; either
# version 2 of the License, or (at your option) any later version.
#
# This library is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.	See the GNU
# Library General Public License for more details.
#
# You should have received a copy of the GNU Library General Public
# License along with this library; if not, write to the Free Software
# Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA  02111-1307	USA

import os
import re
import sys

from Sketch.Base.warn import pdebug
from Sketch import _, Publisher
from Sketch.Base import config, plugins
from Sketch.UI import tkutils
import Sketch

from Sketch.Base.const import CLIPBOARD

from tkinter import Tk, TclError
from Sketch.UI import tkext

from Sketch.UI import tooltips

from Sketch.UI import skpixmaps
pixmaps = skpixmaps.PixmapTk

#
#	file type info
#

def openfiletypes():
    types = [(_("Skencil/Sketch Document"), '.sk')]
    for info in plugins.import_plugins:
        types.append(info.tk_file_type)
    types.append((_("All Files"), '*'))
    types = tuple(types)
    return types

def savefiletypes():
    return nativefiletypes() + exportfiletypes()

def exportfiletypes():
    types = []
    for info in plugins.export_plugins:
        types.append(info.tk_file_type)
    types = tuple(types)
    return types

def nativefiletypes():
    return ((_("Skencil/Sketch Document"), '.sk'),
    )

psfiletypes = (('PostScript', '.ps'),)

imagefiletypes = ((_("All Files"), '*'),
                  (_("Encapsulated PostScript"), ('.eps', '.ps')),
                  (_("JPEG"),	('.jpg', '.jpeg')),
                  (_("PNG"),	'.png'),
                  (_("GIF"),	'.gif'),
                  (_("Portable Bitmap"),	'.pbm'),
                  (_("Portable Graymap"),	'.pgm'),
                  (_("Portable Pixmap"),	'.ppm'),
                  (_("TIFF"),	('.tif', '.tiff')),
                  (_("Windows / OS/2 Bitmap"), '.bmp'),
                  (_("PCX"),	'.pcx'))
bitmapfiletypes = imagefiletypes[:1] + imagefiletypes[2:]


#
#	Application classes
#

class TkApplication:

    # these are passed to Tk() and must be redefined by the subclasses:
    tk_basename = ''
    tk_class_name = ''

    def __init__(self, screen_name = None, geometry = None):
        self.init_tk(screen_name, geometry)

    def init_tk(self, screen_name = None, geometry = None):
        self.root = Tk(screenName = screen_name,
                       baseName = self.tk_basename,
                       className = self.tk_class_name)

        # pax works with the stock _tkinter only with a threaded Tcl:
        # _tkinter releases the GIL around Tcl calls and pax re-acquires
        # it in its callbacks (PyGILState), which would deadlock on the
        # internal Tcl lock of a non-threaded Tcl build.
        if not int(self.root.tk.call('info', 'exists',
                                     'tcl_platform(threaded)')) \
           or not int(self.root.tk.getvar('tcl_platform(threaded)')):
            sys.stderr.write(_(
                'This build of Skencil requires a threaded Tcl runtime:\n'
                'the Tcl variable tcl_platform(threaded) must be set.\n'))
            sys.exit(1)

        # return results of tk.call as strings, like the old paxtkinter
        # module did (tkinter.py sets wantobjects to 1 by default)
        self.root.tk.wantobjects(0)

        tkutils.scale_named_fonts(self.root)
        tkutils.set_ui_font(self.root, config.preferences.ui_font)
        tkutils.set_ui_colors(self.root, config.preferences.ui_color_scheme)
        
        # Reset locale again to make sure we get properly translated
        # messages if desired by the user. For some reason it may
        # have been reset by Tcl/Tk.
        # if this fails it will already have failed in
        # Sketch/__init__.py which also prints a warning.
        try:
            import locale
        except ImportError:
            pass
        else:
            try:
                locale.setlocale(locale.LC_MESSAGES, "")
            except:
                pass

        if not geometry:
            # try to read geometry from resource database
            geometry = self.root.option_get('geometry', 'Geometry')
        if geometry:
            try:
                self.root.geometry(geometry)
            except TclError:
                sys.stderr.write('%s: invalid geometry specification %s'
                                 % (self.tk_basename, geometry))

    def Mainloop(self):
        self.root.mainloop()

    def MessageBox(self, *args, **kw):
        if os.getenv('SKENCIL_TEST_HEADLESS'):
            # unattended test runs must not block on modal message
            # boxes: print the message and answer Cancel (the abort
            # button) without showing anything
            sys.stdout.write('MessageBox: %r %r\n' % (args, kw))
            sys.stdout.flush()
            return tkext.Cancel
        return tkext.MessageDialog(*(self.root,) + args, **kw)

    def GetOpenFilename(self, **kwargs):
        return tkext.GetOpenFilename(*(self.root,), **kwargs)

    def GetSaveFilename(self, **kwargs):
        return tkext.GetSaveFilename(*(self.root,), **kwargs)

    clipboard = None

    def EmptyClipboard(self):
        self.SetClipboard(None)

    def SetClipboard(self, data):
        self.clipboard = data

    def GetClipboard(self):
        return self.clipboard

    def ClipboardContainsData(self):
        return self.clipboard is not None


class ClipboardWrapper:

    def __init__(self, object):
        self.object = object

    def __del__(self):
        pdebug('__del__', '__del__', self)
        self.object.Destroy()

    def Object(self):
        return self.object


class SketchApplication(TkApplication, Publisher):

    tk_basename = 'sketch'
    tk_class_name = 'Sketch'

    def __init__(self, filename, screen_name = None, geometry = None,
                 run_script = None):
        self.filename = filename
        self.geometry = geometry
        self.run_script = run_script
        TkApplication.__init__(self, screen_name = screen_name,
                               geometry = geometry)
        self.build_window()

    def issue_clipboard(self):
        self.issue(CLIPBOARD)

    def SetClipboard(self, data):
        if data is not None:
            data = ClipboardWrapper(data)
        TkApplication.SetClipboard(self, data)
        self.issue_clipboard()

    def AskUser(self, title, message):
        return self.MessageBox(title = title, message = message,
                               buttons = tkext.YesNo) == tkext.Yes

    def Run(self):
        self.SetClipboard(None)
        tooltips.Init(self.root)
        self.main_window.UpdateCommands()
        # Enter Main Loop
        if self.geometry is None and not self.restore_window_geometry():
            width = self.root.winfo_reqwidth()
            height = self.root.winfo_reqheight()
            if width < 800 : width = 800
            if height < 600 : height = 600
            posx = (self.root.winfo_screenwidth() - width)//2
            posy = (self.root.winfo_screenheight() - height)//2
            self.root.geometry('%dx%d%+d%+d' % (width, height, posx, posy))
        self.normal_geometry = None
        self.root.bind('<Configure>', self.root_configured, '+')
        self.main_window.Run()

    def Exit(self):
        self.save_window_geometry()
        pixmaps.clear_cache()
        self.root.destroy()

    #
    #	The geometry of the main window is saved at exit and restored
    #	at startup (unless given on the command line)
    #

    def is_maximized(self):
        return int(self.root.wm_attributes('-zoomed'))

    def root_configured(self, event):
        # remember the geometry of the window when it is not maximized,
        # to be restored when it is no longer maximized
        if event.widget is self.root and not self.is_maximized():
            self.normal_geometry = self.root.geometry()

    def save_window_geometry(self):
        preferences = config.preferences
        maximized = self.is_maximized()
        geometry = self.normal_geometry
        if not maximized:
            geometry = self.root.geometry()
        match = geometry and re.match(r'(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)$',
                                      geometry)
        if match:
            preferences.window_geometry = tuple(map(int, match.groups()))
        preferences.window_maximized = maximized

    def restore_window_geometry(self):
        # Return true if a saved geometry was restored. A window that
        # does not fit on the screen is maximized.
        preferences = config.preferences
        if not preferences.window_geometry:
            return 0
        width, height, posx, posy = preferences.window_geometry
        root = self.root
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        if width > screen_width or height > screen_height:
            width = min(width, screen_width)
            height = min(height, screen_height)
            posx = posy = 0
            maximized = 1
        else:
            posx = max(0, min(posx, screen_width - width))
            posy = max(0, min(posy, screen_height - height))
            maximized = preferences.window_maximized
        root.geometry('%dx%d%+d%+d' % (width, height, posx, posy))
        if maximized:
            root.wm_attributes('-zoomed', 1)
        return 1

    def init_tk(self, screen_name = None, geometry = None):
        TkApplication.init_tk(self, screen_name = screen_name,
                              geometry = geometry)
        root = self.root
        Sketch.init_modules_from_widget(root)
        root.iconbitmap(pixmaps.Icon)
        root.iconmask(pixmaps.Icon_mask)
        root.iconname('Skencil')
        root.group(root)
        config.add_options(root)

    def build_window(self):
        from Sketch.UI.mainwindow import SketchMainWindow
        self.main_window = SketchMainWindow(self, self.filename,
                                            self.run_script)

    def SavePreferences(self, *args):
        config.save_user_preferences()

    def after(self, *args):
        return self.root.after(*args)

    def after_idle(self, *args):
        return self.root.after_idle(*args)

    
