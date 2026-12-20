# ESP-IDF project entry point (used only by the default `esp32dev` env).
# The Arduino env (`esp32dev-arduino`) ignores this file.
cmake_minimum_required(VERSION 3.16.0)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(esp32_blink)
