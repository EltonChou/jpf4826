from jpf4826 import JPF4826Controller

# Usage examples
if __name__ == "__main__":
    controller = JPF4826Controller("/dev/ttyUSB0", address=1)

    # Read temperature
    temp = controller.read_temperature()
    print(f"Temperature: {temp}°C")

    # Set temperature range
    # controller.set_temperature_range(start_temp=30, full_temp=50)

    # Read all fan speeds
    speeds = controller.read_all_fan_speeds()
    print(f"Fan speeds: {speeds}")

    # Set manual speed to 75%
    # controller.set_manual_speed(75)

    # Check fan status
    status = controller.read_fan_status()
    print(f"Fan status: {status}")

    # Exit manual mode
    # controller.exit_manual_mode()
