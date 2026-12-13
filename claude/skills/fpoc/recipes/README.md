# Recipes - POC pattern cards

Open the card(s) matching the brief before exploring the SDK. Each card: SDK queries to run,
driver to expect, plan entries, integration steps, pitfalls, an acceptance pattern. Cards are
family-neutral: the SDK index tells which driver this part really has (`S sdk drivers <ip>`).

| Card | Typical customer ask |
|---|---|
| i2c_sensor.md | read a sensor / EEPROM over I2C, print or stream values |
| spi_device.md | SPI flash, ADC, display controller, external MCU link |
| uart_bridge.md | UART/RS-485 protocol, command shell, modem/GNSS |
| adc_sampling.md | analog measurements, triggered sampling, simple DSP |
| pwm_motor.md | PWM, LED dimming, BLDC/stepper drive, encoder/QDC |
| can_bus.md | CAN / CAN FD node, loopback demo |
| eiq_ml.md | ML inference (eIQ, NPU on MCX N, TFLM on RT) |
| low_power.md | sleep/deep-sleep current demo with wake-up source |
| display_gui.md | LCD + touch, LVGL |

New card: copy one, keep it short, cite SDK example names (not file contents).
