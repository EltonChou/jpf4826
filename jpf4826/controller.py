import enum
import serial
import struct


class FunctionCode(enum.IntEnum):
    READ = 0x03
    WRITE = 0x06


class Register(enum.IntEnum):
    TEMPERATURE = 0x0000
    FAN_STATUS = 0x0001
    MODBUS_ADDR = 0x0002
    MANUAL_SPEED = 0x0003
    TEMP_START_FULL = 0x0004
    WORK_MODE = 0x0005
    FAN_QTY = 0x0006
    FAN_SPD_1 = 0x0007
    FAN_SPD_2 = 0x0008
    FAN_SPD_3 = 0x0009
    FAN_SPD_4 = 0x000A
    PWM_FREQ = 0x000B
    TEMP_START = 0x000C
    TEMP_FULL = 0x000D
    FAULT_CODE = 0x000E
    RESET = 0x0020


MIN_READABLE_REGISTER = Register.TEMPERATURE
MAX_READABLE_REGISTER = Register.FAULT_CODE
WRITABLE_REGISTERS = {
    Register.MODBUS_ADDR,
    Register.MANUAL_SPEED,
    Register.TEMP_START_FULL,
    Register.WORK_MODE,
    Register.FAN_QTY,
    Register.PWM_FREQ,
    Register.TEMP_START,
    Register.TEMP_FULL,
    Register.RESET,
}


class JPF4826Controller:
    def __init__(self, port, address=1):
        self.serial = serial.Serial(
            port=port, baudrate=9600, bytesize=8, parity="N", stopbits=1, timeout=1
        )
        self.address = address

    def _calculate_crc16(self, data: bytes):
        """Calculate Modbus CRC16 (LSB first)"""
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 0x0001:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
        return struct.pack("<H", crc)  # Little-endian for Modbus CRC

    @staticmethod
    def _fan_register(fan_number: int) -> Register:
        """Get the register for a specific fan speed (1-4)"""
        if fan_number == 1:
            return Register.FAN_SPD_1
        elif fan_number == 2:
            return Register.FAN_SPD_2
        elif fan_number == 3:
            return Register.FAN_SPD_3
        elif fan_number == 4:
            return Register.FAN_SPD_4
        raise ValueError("Fan number must be between 1 and 4")

    @staticmethod
    def _calculate_temperature(raw_value: int) -> int:
        """Convert raw temperature value to Celsius"""
        return raw_value - 40

    @staticmethod
    def _calculate_raw_temperature(celsius: int) -> int:
        """Convert Celsius temperature to raw value"""
        return celsius + 40

    def read_register(self, register: Register, count=1):
        """Generic register read (Function 0x03)"""
        if count < 1:
            raise ValueError("Count must be at least 1")
        if register < MIN_READABLE_REGISTER or register > MAX_READABLE_REGISTER:
            raise ValueError("Register read out of range")
        if (register + count - 1) > Register.FAULT_CODE:
            raise ValueError("Register read out of range")

        cmd = struct.pack(">BBHH", self.address, FunctionCode.READ, register, count)
        cmd += self._calculate_crc16(cmd)

        self.serial.write(cmd)
        expected_len = 5 + (count * 2)
        response = self.serial.read(expected_len)

        if len(response) == expected_len:
            return response[3:-2]  # Return data bytes only
        return None

    def write_register(self, register: Register, value: int):
        """Generic register write (Function 0x06)"""
        if register not in WRITABLE_REGISTERS:
            raise ValueError("Register is not writable")
        cmd = struct.pack(">BBHH", self.address, FunctionCode.WRITE, register, value)
        cmd += self._calculate_crc16(cmd)

        self.serial.write(cmd)
        response = self.serial.read(8)
        return len(response) == 8

    def read_temperature(self):
        """Read current temperature"""
        data = self.read_register(Register.TEMPERATURE)
        if data:
            temp_raw = struct.unpack(">H", data)[0]
            return self._calculate_temperature(temp_raw)
        return None

    def read_fan_status(self):
        """Read fan status bitmap"""
        data = self.read_register(Register.FAN_STATUS)
        if data:
            status = struct.unpack(">H", data)[0]
            return {
                "fan1": bool(status & 0x01),
                "fan2": bool(status & 0x02),
                "fan3": bool(status & 0x04),
                "fan4": bool(status & 0x08),
            }
        return None

    def set_temperature_range(self, start_temp, full_temp):
        """Set start and full speed temperatures"""
        # Pack L and H into one 16-bit value
        l_val = self._calculate_raw_temperature(start_temp)
        h_val = self._calculate_raw_temperature(full_temp)
        combined = (l_val << 8) | h_val
        return self.write_register(Register.TEMP_START_FULL, combined)

    def set_start_temperature(self, temp):
        """Set start temperature only"""
        return self.write_register(
            Register.TEMP_START, self._calculate_raw_temperature(temp)
        )

    def set_full_temperature(self, temp):
        """Set full speed temperature only"""
        return self.write_register(
            Register.TEMP_FULL, self._calculate_raw_temperature(temp)
        )

    def set_manual_speed(self, speed_percent: int):
        """Set manual speed (0-100%)"""
        speed = max(0, min(100, speed_percent))
        return self.write_register(Register.MANUAL_SPEED, speed)

    def exit_manual_mode(self):
        """Exit manual mode and restore temperature control"""
        return self.write_register(Register.MANUAL_SPEED, 0xFFFF)

    def read_fan_speed(self, fan_number: int):
        """Read fan RPM (fan_number: 1-4)"""
        if not 1 <= fan_number <= 4:
            return None

        data = self.read_register(self._fan_register(fan_number))
        if data:
            return struct.unpack(">H", data)[0]
        return None

    def read_all_fan_speeds(self):
        """Read all 4 fan speeds at once"""
        data = self.read_register(Register.FAN_SPD_1, count=4)
        if data:
            speeds = struct.unpack(">HHHH", data)
            return {
                "fan1": speeds[0],
                "fan2": speeds[1],
                "fan3": speeds[2],
                "fan4": speeds[3],
            }
        return None

    def set_fan_quantity(self, quantity: int):
        """Set number of fans (0-4)"""
        if not 0 <= quantity <= 4:
            return False
        return self.write_register(Register.FAN_QTY, quantity)

    def set_work_mode(self, minimum_speed_mode=True):
        """Set work mode
        True = Minimum speed mode (20% below threshold)
        False = Shutdown mode (0% below threshold)
        """
        return self.write_register(
            Register.WORK_MODE, 0x0001 if minimum_speed_mode else 0x0000
        )

    def read_fault_code(self):
        """Read fan fault status"""
        data = self.read_register(Register.FAULT_CODE)
        if data:
            fault = struct.unpack(">H", data)[0]
            return {
                "fan1": bool(fault & 0x01),
                "fan2": bool(fault & 0x02),
                "fan3": bool(fault & 0x04),
                "fan4": bool(fault & 0x08),
            }
        return None

    def reset_controller(self):
        """Reset/restart the controller"""
        return self.write_register(Register.RESET, 0x00AA)

    def set_address(self, new_address: int):
        """Set new Modbus address (1-247)"""
        if not 1 <= new_address <= 247:
            return False
        success = self.write_register(Register.MODBUS_ADDR, new_address)
        if success:
            self.address = new_address
        return success


