# Copyright (C) 2026 Jan Balák
# This file is covered by the GNU General Public License.
# See the file COPYING.txt for more details.

"""Sanity test suite for verifying the unit test runner is set up correctly."""

import unittest


class TestSanity(unittest.TestCase):
	"""Minimal sanity test suite; add real tests for lastItemAnnouncer alongside this file."""

	def test_runner_handles_passing_tests(self):
		"""Ensure that the test runner correctly detects passing tests."""
		self.assertTrue(True)
