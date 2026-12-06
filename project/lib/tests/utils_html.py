from typing import Callable

import bs4


class HtmlAssertionsMixin:

    assertEqual: Callable
    assertHTMLEqual: Callable
    assertIn: Callable

    def _assert_row_values(self, row, expected_row, column_names, row_number):
        cells = row.select('td')
        cell_contents = [
            ''.join([str(item) for item in cell.contents])
            for cell in cells
        ]

        if isinstance(expected_row, dict):
            # expected_row only has dict entries for the cell values
            # that are to be checked. dict keys are the column names.
            actual_values = dict(zip(column_names, cell_contents))

            for key, expected_value in expected_row.items():
                actual_value = actual_values.get(key)
                if actual_value is None and key not in column_names:
                    raise AssertionError(f"'{key}' isn't a table column")
                self.assertHTMLEqual(
                    actual_values.get(key),
                    # Tolerate integers as expected content
                    str(expected_value),
                    msg=f"Body row {row_number}, {key} cell"
                        f" should have expected content"
                )
        else:
            # expected_row is a list of all the cells' values.
            for cell_number, actual_value, expected_value in zip(
                range(1, 1+len(cell_contents)), cell_contents, expected_row
            ):
                # Any element specified as None is considered a
                # "don't care" value which shouldn't be checked.
                if expected_value is None:
                    continue

                self.assertHTMLEqual(
                    actual_value,
                    str(expected_value),
                    msg=f"Body row {row_number}, cell {cell_number}"
                        f" should have expected content"
                )

    def assert_table_values(
        self, table_soup: bs4.element.Tag,
        expected_values: list[dict|list],
    ):
        # Get column names from the th elements in the thead.
        column_names = [th.text for th in table_soup.select('thead th')]
        # Only check body rows (from the tbody part of the table).
        body_rows = table_soup.select('tbody > tr')

        self.assertEqual(
            len(body_rows), len(expected_values),
            msg="Should have expected number of table body rows")

        for row_number, row, expected_row in zip(
            range(1, 1+len(body_rows)), body_rows, expected_values
        ):
            self._assert_row_values(
                row, expected_row, column_names, row_number)

    def assert_table_row_values(
        self, table_soup: bs4.element.Tag,
        expected_values: dict|list,
        row_number: int,
    ):
        # Get column names from the th elements in the thead.
        column_names = [th.text for th in table_soup.select('thead th')]
        body_rows = table_soup.select('tbody > tr')
        row = body_rows[row_number - 1]

        self._assert_row_values(
            row, expected_values, column_names, row_number)

    def assert_top_message(self, page_soup, expected_message):
        messages_ul_soup = page_soup.select('ul.messages')[0]
        if not messages_ul_soup:
            raise AssertionError("Page doesn't have any top messages.")
        li_texts = [li_soup.text for li_soup in messages_ul_soup.select('li')]
        self.assertIn(
            expected_message, li_texts,
            msg="Expected top-message should be in page")

    def assert_sensitive_variable(
        self,
        errorlog_html: str,
        code_filepath: str,
        function_name: str,
        variable_name: str,
        variable_unredacted_display: str,
    ):
        """
        Assert that the variable `variable_name` of function `function_name`
        in file `code_filepath` has its value redacted from the errorlog
        content `errorlog_html`. `variable_unredacted_display` is what would
        show if it weren't redacted.

        `code_filepath` is the last part of the filepath; you
        decide how much of the filepath must be specified to be unambiguous.
        Examples that would work: `accounts/utils.py`,
        `project/accounts/utils.py`
        """

        errorlog_soup = bs4.BeautifulSoup(errorlog_html, 'html.parser')

        traceback_ul = errorlog_soup.select('ul.traceback')[0]
        # Traceback frames with CoralNet code, not Django or other package code.
        traceback_first_party_frame_lis = traceback_ul.select('li.frame.user')

        authenticate_frame_li = None
        for frame_li in traceback_first_party_frame_lis:
            code_fname = frame_li.select('code.fname')[0]
            fname_text = code_fname.get_text()
            pre_context_ol = frame_li.select('ol.pre-context')[0]
            top_context_item = pre_context_ol.select('li')[0]
            top_context_text = top_context_item.get_text()
            if (
                fname_text.strip().endswith(code_filepath)
                and top_context_text.strip().startswith(f'def {function_name}(')
            ):
                authenticate_frame_li = frame_li
                break
        self.assertIsNotNone(
            authenticate_frame_li,
            msg=f"Traceback should have a frame for the {function_name}()"
                f" method of {code_filepath}",
        )

        vars_table = authenticate_frame_li.select('table.vars')[0]
        target_var_tr = None
        for var_tr in vars_table.select('tbody > tr'):
            first_cell = var_tr.select('td')[0]
            if first_cell.get_text().strip() == variable_name:
                target_var_tr = var_tr
                break
        self.assertIsNotNone(
            target_var_tr,
            msg=f"Variables table should have a row for the {variable_name}"
                f" variable of {function_name}()",
        )

        value_display_cell = target_var_tr.select('td')[1]
        value_display = value_display_cell.get_text().strip()
        self.assertEqual(
            value_display,
            "'********************'",
            msg=f"{variable_name} value should be redacted due to the use of"
                " @sensitive_variables()",
        )

        self.assertNotIn(
            variable_unredacted_display,
            errorlog_html,
            msg=f"The {variable_name} value should be nowhere in the entire"
                " ErrorLog HTML",
        )

    def assert_sensitive_post_parameter(
        self,
        errorlog_html: str,
        parameter_name: str,
        parameter_unredacted_display: str,
    ):
        """
        Assert that the POST parameter `parameter_name` has its value
        redacted from the errorlog content `errorlog_html`.
        `parameter_unredacted_display` is what would show if it weren't
        redacted.
        """

        errorlog_soup = bs4.BeautifulSoup(errorlog_html, 'html.parser')

        requestinfo_div_children = [
            c for c in errorlog_soup.select('div#requestinfo')[0].children]

        index_of_post_info_h3 = None
        for index, child in enumerate(requestinfo_div_children):
            if child.name == 'h3' and child.attrs['id'] == 'post-info':
                index_of_post_info_h3 = index
                break
        self.assertIsNotNone(
            index_of_post_info_h3,
            msg="h3#post-info element should exist in the errorlog",
        )

        post_parameters_table = None
        for child in requestinfo_div_children[index_of_post_info_h3:]:
            if child.name == 'table':
                post_parameters_table = child
                break
        self.assertIsNotNone(
            post_parameters_table,
            msg="A table should exist after the h3#post-info element"
                " (it's expected to be the POST parameters table)"
                " in the errorlog",
        )

        target_parameter_tr = None
        for parameter_tr in post_parameters_table.select('tbody > tr'):
            first_cell = parameter_tr.select('td')[0]
            if first_cell.get_text().strip() == parameter_name:
                target_parameter_tr = parameter_tr
                break
        self.assertIsNotNone(
            target_parameter_tr,
            msg=f"POST parameters table should have a row for the"
                f" {parameter_name} parameter",
        )

        value_display_cell = target_parameter_tr.select('td')[1]
        value_display = value_display_cell.get_text().strip()
        self.assertEqual(
            value_display,
            "'********************'",
            msg=f"{parameter_name} value should be redacted due to the use of"
                " @sensitive_post_parameters()",
        )

        self.assertNotIn(
            parameter_unredacted_display,
            errorlog_html,
            msg=f"The {parameter_name} value should be nowhere in the entire"
                " ErrorLog HTML",
        )
