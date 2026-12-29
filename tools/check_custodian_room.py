"""Exercise the exact imported event repair, without a Workshop installation."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_collection import custodian_room

CALL = b"store_galactic_community_leader_backup_data = {\n\troom = yes\n}"
FILES = ('events/diplo_events.txt', 'events/!nemesis_custodian_diplo_events.txt')


class Room(unittest.TestCase):
    def test_align_only_the_unique_argument(self):
        for path in FILES:
            for nl in (b'\n', b'\r\n'):
                text = b'\xef\xbb\xbf' + nl + b'\t' + CALL.replace(b'\n', nl) + nl
                result = custodian_room(path, text)
                self.assertEqual(result, text.replace(b'room = yes', b'ROOM = yes'))
                self.assertEqual(result, custodian_room(path, result))

    def test_keep_unrelated_code_and_multi_parameter_calls(self):
        for text in (b'# '+CALL, CALL.replace(b'yes', b'no'),
                     CALL.replace(b'room = yes',b'room = yes\n\tNAME = yes'),
                     CALL.replace(b'store_galactic_community_leader', b'store_country'),
                     CALL.replace(b'room = yes',b'room = $ROOM|no$')):
            self.assertEqual(text, custodian_room(FILES[0],text))
        self.assertEqual(CALL, custodian_room('events/sihai.txt', CALL))


if __name__ == '__main__':
    unittest.main()
