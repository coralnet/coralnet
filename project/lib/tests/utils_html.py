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
