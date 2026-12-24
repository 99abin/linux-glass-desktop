#!/usr/bin/python3
"""Files conversion action with desktop progress/result notifications."""
import argparse
from gi.repository import Gio, GLib
from conversion import convert


def notify(summary,body,replace=0,error=False):
    try:
        bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
        result=bus.call_sync('org.freedesktop.Notifications','/org/freedesktop/Notifications',
                             'org.freedesktop.Notifications','Notify',
                             GLib.Variant('(susssasa{sv}i)',('Files',replace,'application-pdf',summary,
                                 GLib.markup_escape_text(body),[],{'urgency':GLib.Variant('y',2 if error else 1)},
                                 0 if error else 6000)),GLib.VariantType.new('(u)'),
                             Gio.DBusCallFlags.NONE,5000,None)
        return result.unpack()[0]
    except GLib.Error:
        return 0


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',required=True)
    args=parser.parse_args()
    progress=notify('Converting to PDF…','Your DOCX will remain unchanged.')
    try:
        output=convert(args.source)
        notify('PDF created',str(output),progress)
        return 0
    except Exception as exc:
        notify('Could not create PDF',str(exc),progress,error=True)
        return 1

if __name__=='__main__':raise SystemExit(main())
