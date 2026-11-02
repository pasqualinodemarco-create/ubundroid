import unittest
from contextlib import ExitStack
from unittest.mock import MagicMock, Mock, patch
from ubundroid import shifted_month, show_date_picker
from test_file_workspace import Variable

class CalendarTests(unittest.TestCase):
    def test_month_and_year_navigation_at_boundaries(self):
        self.assertEqual(shifted_month(2026,12,1),(2027,1))
        self.assertEqual(shifted_month(2026,1,-1),(2025,12))
        self.assertEqual(shifted_month(2024,2,12),(2025,2))
        self.assertEqual(shifted_month(1,1,-12),(1,1))
        self.assertEqual(shifted_month(9999,12,12),(9999,12))

    def picker(self,stack,value):
        top=stack.enter_context(patch('ubundroid.tk.Toplevel'))
        popup=top.return_value
        for method,number in [('winfo_screenwidth',1920),('winfo_screenheight',1080),('winfo_reqwidth',370),('winfo_reqheight',350)]:getattr(popup,method).return_value=number
        stack.enter_context(patch('ubundroid.tk.StringVar',Variable))
        stack.enter_context(patch('ubundroid.ttk.Frame'))
        stack.enter_context(patch('ubundroid.ttk.Label'))
        buttons=stack.enter_context(patch('ubundroid.ttk.Button'))
        parent=MagicMock()
        for method,number in [('winfo_rootx',1800),('winfo_rooty',950),('winfo_height',30)]:getattr(parent,method).return_value=number
        variable=Variable(value=value);changed=Mock()
        show_date_picker(parent,variable,changed)
        return popup,buttons,variable,changed

    def test_leap_day_selection_formats_and_applies(self):
        with ExitStack() as stack:
            popup,buttons,variable,changed=self.picker(stack,'10/02/2024')
            choose=next(c.kwargs['command'] for c in buttons.call_args_list if c.kwargs.get('text')=='29')
            choose()
            self.assertEqual(variable.get(),'29/02/2024')
            changed.assert_called_once_with()
            popup.destroy.assert_called_once()
            popup.geometry.assert_called_once_with('+1550+730')

    def test_without_limit_clears_date(self):
        with ExitStack() as stack:
            popup,buttons,variable,changed=self.picker(stack,'10/02/2024')
            choose=next(c.kwargs['command'] for c in buttons.call_args_list if c.kwargs.get('text')=='Senza limite')
            choose()
            self.assertEqual(variable.get(),'')
            changed.assert_called_once_with()

    def test_cancel_leaves_filter_unchanged(self):
        with ExitStack() as stack:
            popup,buttons,variable,changed=self.picker(stack,'10/02/2024')
            next(c.kwargs['command'] for c in buttons.call_args_list if c.kwargs.get('text')=='Annulla')()
            self.assertEqual(variable.get(),'10/02/2024')
            changed.assert_not_called()
