from pytest_mock import MockerFixture
import pytest
from jpf4826 import JPF4826Controller


@pytest.fixture
def controller(mocker: MockerFixture) -> JPF4826Controller:
    mocker.patch("serial.Serial.open")
    return JPF4826Controller("/dev/ttyUSB0", address=1)


class TestController:
    def test_read_temperature(
        self, mocker: MockerFixture, controller: JPF4826Controller
    ):
        mocker.patch("serial.Serial.write")
        mocker.patch(
            "serial.Serial.read",
            return_value=bytes([0x01, 0x03, 0x02, 0x00, 0x50, 0x79, 0x84]),
        )

        temp = controller.read_temperature()
        assert temp == 40

    def test_read_fan_status(
        self, mocker: MockerFixture, controller: JPF4826Controller
    ):
        mocker.patch("serial.Serial.write")
        mocker.patch(
            "serial.Serial.read",
            return_value=bytes([0x01, 0x03, 0x02, 0x00, 0x01, 0x79, 0x84]),
        )

        status = controller.read_fan_status()
        assert status == {"fan1": True, "fan2": False, "fan3": False, "fan4": False}
