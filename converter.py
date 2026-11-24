import unittest

class Converter:
    @staticmethod
    def do(x: float) -> int:
        if x >= 100.7:
            return 1000
        elif x > 0:
            return int(x)
        elif x == 0.0:
            raise ValueError("Аргумент не может быть равен 0.0")
        elif x >= -30.4:
            return int(x) - 5
        else:
            return -2000
        

class TestConverter(unittest.TestCase):

    def test_upper_boundary_100_7(self):
        self.assertEqual(Converter.do(100.7), 1000)

    def test_above_upper_boundary(self):
        self.assertEqual(Converter.do(100.8), 1000)
        self.assertEqual(Converter.do(500.0), 1000)
        self.assertEqual(Converter.do(1000000.5), 1000)

    def test_just_below_upper_boundary(self):
        self.assertEqual(Converter.do(100.6), 100)

    def test_positive_range(self):
        self.assertEqual(Converter.do(65.7), 65)
        self.assertEqual(Converter.do(1.0), 1)
        self.assertEqual(Converter.do(0.1), 0)
        self.assertEqual(Converter.do(99.9), 99)

    def test_zero_raises(self):
        with self.assertRaises(ValueError):
            Converter.do(0.0)

    def test_zero_negative_form_raises(self):
        with self.assertRaises(ValueError):
            Converter.do(-0.0)

    def test_lower_boundary_minus_30_4(self):
        self.assertEqual(Converter.do(-30.4), -35)

    def test_just_above_lower_boundary(self):
        self.assertEqual(Converter.do(-30.3), -35)

    def test_negative_range(self):
        self.assertEqual(Converter.do(-0.1), -5)
        self.assertEqual(Converter.do(-1.5), -6)
        self.assertEqual(Converter.do(-10.9), -15)
        self.assertEqual(Converter.do(-25.7), -30) 

    def test_lower_boundary_minus_30_5(self):
        self.assertEqual(Converter.do(-30.5), -2000)

    def test_below_lower_boundary(self):
        self.assertEqual(Converter.do(-30.6), -2000)
        self.assertEqual(Converter.do(-94.5), -2000)
        self.assertEqual(Converter.do(-1000000.0), -2000)


if __name__ == "__main__":
    unittest.main()