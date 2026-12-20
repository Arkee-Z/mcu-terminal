/*
 * STM32F103C8T6 "Blue Pill" blink example.
 *
 * Hardware: PC13 drives the on-board LED, active low (pin low = LED on).
 * Route:    PlatformIO + STM32Cube HAL, flashed via ST-Link V2 / SWD.
 *
 * The blink is deliberately slow (toggle every 500 ms) so that GPIOC->ODR
 * can be sampled over SWD at two different times to prove the firmware is
 * actually executing, without needing to see the LED.
 *
 * SWD evidence register: GPIOC->ODR = 0x4001100C, bit 13.
 */
#include "stm32f1xx_hal.h"

#define LED_GPIO_PORT GPIOC
#define LED_PIN       GPIO_PIN_13

static void led_init(void)
{
    /* Enable the GPIOC peripheral clock (APB2). */
    __HAL_RCC_GPIOC_CLK_ENABLE();

    /* Active-low LED: drive the pin high (LED off) before enabling output. */
    HAL_GPIO_WritePin(LED_GPIO_PORT, LED_PIN, GPIO_PIN_SET);

    GPIO_InitTypeDef init = {0};
    init.Pin = LED_PIN;
    init.Mode = GPIO_MODE_OUTPUT_PP;
    init.Pull = GPIO_NOPULL;
    init.Speed = GPIO_SPEED_FREQ_LOW;
    HAL_GPIO_Init(LED_GPIO_PORT, &init);
}

int main(void)
{
    /* HSI 8 MHz (reset default). HAL_Init() also starts the 1 ms SysTick. */
    HAL_Init();
    led_init();

    for (;;)
    {
        HAL_GPIO_TogglePin(LED_GPIO_PORT, LED_PIN);
        HAL_Delay(500);
    }
}

/* HAL_Delay() needs the SysTick interrupt to advance the HAL tick. */
void SysTick_Handler(void)
{
    HAL_IncTick();
}
