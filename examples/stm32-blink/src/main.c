/*
 * STM32F103C8T6 blink + USART1 serial output.
 *
 * Hardware: PC13 drives the on-board LED, active low (pin low = LED on).
 * Route:    PlatformIO + STM32Cube HAL, flashed via ST-Link V2 / SWD
 *           (default env) or UART bootloader + stm32flash (env f103-serial).
 *
 * Serial: USART1 on PA9 (TX) / PA10 (RX), 115200 8N1. On this machine a CH340
 *         USB-UART adapter is wired to PA9/PA10 and enumerates as COM9.
 *
 * The blink is deliberately slow (toggle every 500 ms) so that GPIOC->ODR can
 * be sampled over SWD and so the serial output shows one line per toggle.
 *
 * SWD evidence register: GPIOC->ODR = 0x4001100C, bit 13.
 */
#include "stm32f1xx_hal.h"

#include <string.h>

#define LED_GPIO_PORT GPIOC
#define LED_PIN       GPIO_PIN_13

static UART_HandleTypeDef huart1;

static void uart_write(const char *text)
{
    HAL_UART_Transmit(&huart1, (uint8_t *)text, (uint16_t)strlen(text), HAL_MAX_DELAY);
}

static void uart_init(void)
{
    /* USART1 default pins: PA9 = TX (AF push-pull), PA10 = RX (input). */
    __HAL_RCC_USART1_CLK_ENABLE();
    __HAL_RCC_GPIOA_CLK_ENABLE();

    GPIO_InitTypeDef gpio = {0};
    gpio.Pin = GPIO_PIN_9;
    gpio.Mode = GPIO_MODE_AF_PP;
    gpio.Speed = GPIO_SPEED_FREQ_HIGH;
    HAL_GPIO_Init(GPIOA, &gpio);

    gpio.Pin = GPIO_PIN_10;
    gpio.Mode = GPIO_MODE_INPUT;
    gpio.Pull = GPIO_PULLUP;
    HAL_GPIO_Init(GPIOA, &gpio);

    huart1.Instance = USART1;
    huart1.Init.BaudRate = 115200;
    huart1.Init.WordLength = UART_WORDLENGTH_8B;
    huart1.Init.StopBits = UART_STOPBITS_1;
    huart1.Init.Parity = UART_PARITY_NONE;
    huart1.Init.Mode = UART_MODE_TX_RX;
    huart1.Init.HwFlowCtl = UART_HWCONTROL_NONE;
    huart1.Init.OverSampling = UART_OVERSAMPLING_16;

    if (HAL_UART_Init(&huart1) != HAL_OK)
    {
        for (;;)
        {
            /* USART1 init failed; stop here. */
        }
    }
}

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
    /* When the application is started by the UART bootloader's GO command
     * (BOOT0 high at reset), the Cortex-M3 vector-table offset may still point
     * at system memory. Point it at flash before HAL_Init() enables SysTick;
     * otherwise the first SysTick exception vectors into the bootloader and
     * the application never gets to run its loop. Safe for a normal reset too. */
    SCB->VTOR = FLASH_BASE;
    __DSB();
    __ISB();

    /* HSI 8 MHz (reset default). HAL_Init() also starts the 1 ms SysTick. */
    HAL_Init();
    led_init();
    uart_init();

    uart_write("\r\nSTM32F103 blink: LED on PC13, USART1 PA9/PA10 115200 8N1\r\n");

    for (;;)
    {
        HAL_GPIO_TogglePin(LED_GPIO_PORT, LED_PIN);
        uart_write(HAL_GPIO_ReadPin(LED_GPIO_PORT, LED_PIN) == GPIO_PIN_RESET
                       ? "LED ON\r\n"
                       : "LED OFF\r\n");
        HAL_Delay(500);
    }
}

/* HAL_Delay() needs the SysTick interrupt to advance the HAL tick. */
void SysTick_Handler(void)
{
    HAL_IncTick();
}
