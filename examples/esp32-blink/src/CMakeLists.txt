# ESP-IDF component registration (used only by the default `esp32dev` env).
# Only the ESP-IDF source is listed here; the Arduino source is built by the
# `esp32dev-arduino` env through PlatformIO's SCons builder instead.
idf_component_register(SRCS "idf_main.c" INCLUDE_DIRS "")
