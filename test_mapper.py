import unittest
from unittest.mock import patch, MagicMock, call
from mapper import Mapping, Output, preset, e


class TestMapper(unittest.TestCase):
    def frame(self, x=0, y=0, buttons=(False,False)):
        return self.mapping.frame([x,y,0,0,0,0], buttons)

    def test_stick(self):
        self.mapping = Mapping(preset())
        self.assertEqual(self.frame(.11,-1)[0],[0,-32767,0,0,0,0])
        self.assertEqual(self.frame(.56,1)[0][:2],[16384,32767])
        self.assertEqual(self.frame(buttons=(True,True))[1],{(0,304),(0,305)})

    def test_wasd(self):
        self.mapping = Mapping(preset(True))
        self.assertFalse(self.mapping.pad)
        self.assertEqual(self.frame(-1,-1)[1],{(1,e.KEY_A),(1,e.KEY_W)})
        self.assertEqual(self.frame(.36)[1],set())
        self.assertEqual(self.frame(.5)[1],{(1,e.KEY_D)})
        self.assertEqual(self.frame(.36)[1],{(1,e.KEY_D)})
        self.assertEqual(self.frame(.2)[1],set())

    def test_curve(self):
        config = preset()
        config[0][0][:5] = ['RT',True,0,2,2]
        self.mapping = Mapping(config)
        self.assertEqual(self.frame(-.5)[0][-1],128)
        self.assertEqual(self.frame(1)[0][-1],0)
        self.assertEqual(self.frame(-1)[0][-1],255)

    def test_conflicts(self):
        config = preset()
        config[0][1][0] = 'Left X'
        with self.assertRaises(ValueError):
            Mapping(config)

    @patch('mapper.UInput')
    def test_mixed_release(self, create):
        pad, keyboard = MagicMock(), MagicMock()
        create.side_effect = [pad, keyboard]
        config = preset()
        config[0][0][-1] = config[1][0] = 'Key SPACE'
        self.mapping = Mapping(config)
        out = Output(self.mapping)
        out.send(*self.frame(1))
        out.send(*self.frame(buttons=(True,False)))
        out.close()
        self.assertEqual(keyboard.write.call_args_list,
                         [call(1,e.KEY_SPACE,1),call(1,e.KEY_SPACE,0)])
        self.assertEqual(pad.write.call_args_list,[call(3,0,32767),call(3,0,0)])
        pad.close.assert_called_once()
        keyboard.close.assert_called_once()
