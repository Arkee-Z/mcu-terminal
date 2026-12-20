/* ESP32 ESP-IDF blink + serial print.
 * Default environment: `esp32dev` (framework = espidf).
 *
 * LED: GPIO2 (onboard LED on most ESP32 DevKit boards, active high).
 * Console: UART0, 115200 8N1 (default ESP-IDF console).
 */

#include <stdio.h>

#include "driver/gpio.h"
#include "esp_chip_info.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define LED_GPIO GPIO_NUM_2

void app_main(void)
{
    esp_chip_info_t chip_info;
    esp_chip_info(&chip_info);

    printf("\nESP-IDF blink: LED on GPIO2, serial 115200 8N1\n");
    printf("target=%s, cores=%d\n", CONFIG_IDF_TARGET, chip_info.cores);

    gpio_reset_pin(LED_GPIO);
    gpio_set_direction(LED_GPIO, GPIO_MODE_OUTPUT);

    for (;;) {
        gpio_set_level(LED_GPIO, 1);
        printf("LED ON\n");
        vTaskDelay(pdMS_TO_TICKS(500));
        gpio_set_level(LED_GPIO, 0);
        printf("LED OFF\n");
        vTaskDelay(pdMS_TO_TICKS(500));
    }
}
