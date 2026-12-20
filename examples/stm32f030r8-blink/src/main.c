/*
 * STM32F030R8 (NUCLEO-F030R8) blink + serial output.
 *
 * LED:    LD2 on PA5 (active high on the Nucleo board).
 * Serial: USART2, PA2 (TX) / PA3 (RX), 115200 8N1.
 *         On the NUCLEO-F030R8 the onboard ST-Link V2-1 virtual COM port is
 *         connected to USART2, so `monitor -Target stm32 -Port COM8` shows the
 *         prints below (COM number depends on the host).
 *
 * The firmware prints "LED ON"/"LED OFF" every 500 ms, so serial output is an
 * independent proof that the program is running even without watching the LED.
 */
#include "stm32f0xx_hal.h"

#include <string.h>

#define LED_PORT GPIOA
#define LED_PIN  GPIO_PIN_5

static UART_HandleTypeDef huart2;

static void uart_write(const char *text)
{
    HAL_UART_Transmit(&huart2, (uint8_t *)text, (uint16_t)strlen(text), HAL_MAX_DELAY);
}

static void uart_init(void)
{
    __HAL_RCC_USART2_CLK_ENABLE();
    __HAL_RCC_GPIOA_CLK_ENABLE();

    GPIO_InitTypeDef gpio = {0};
    gpio.Pin = GPIO_PIN_2 | GPIO_PIN_3;
    gpio.Mode = GPIO_MODE_AF_PP;
    gpio.Pull = GPIO_PULLUP;
    gpio.Speed = GPIO_SPEED_FREQ_HIGH;
    gpio.Alternate = GPIO_AF1_USART2;
    HAL_GPIO_Init(GPIOA, &gpio);

    huart2.Instance = USART2;
    huart2.Init.BaudRate = 115200;
    huart2.Init.WordLength = UART_WORDLENGTH_8B;
    huart2.Init.StopBits = UART_STOPBITS_1;
    huart2.Init.Parity = UART_PARITY_NONE;
    huart2.Init.Mode = UART_MODE_TX_RX;
    huart2.Init.HwFlowCtl = UART_HWCONTROL_NONE;
    huart2.Init.OverSampling = UART_OVERSAMPLING_16;

    if (HAL_UART_Init(&huart2) != HAL_OK)
    {
        for (;;)
        {
            /* USART2 init failed; stop here. */
        }
    }
}

static void led_init(void)
{
    __HAL_RCC_GPIOA_CLK_ENABLE();

    GPIO_InitTypeDef gpio = {0};
    gpio.Pin = LED_PIN;
    gpio.Mode = GPIO_MODE_OUTPUT_PP;
    gpio.Pull = GPIO_NOPULL;
    gpio.Speed = GPIO_SPEED_FREQ_LOW;
    HAL_GPIO_Init(LED_PORT, &gpio);

    /* Nucleo LD2 is active high: start with the LED off. */
    HAL_GPIO_WritePin(LED_PORT, LED_PIN, GPIO_PIN_RESET);
}

int main(void)
{
    /* HSI 8 MHz is the reset clock; HAL_Init() also starts the 1 ms SysTick. */
    HAL_Init();
    led_init();
    uart_init();

    uart_write("\r\nSTM32F030R8 blink: LED on PA5, USART2 115200 8N1 (ST-Link VCP)\r\n");

    for (;;)
    {
        HAL_GPIO_TogglePin(LED_PORT, LED_PIN);
        uart_write(HAL_GPIO_ReadPin(LED_PORT, LED_PIN) == GPIO_PIN_SET
                       ? "LED ON\r\n"
                       : "LED OFF\r\n");
        HAL_Delay(500);
    }
}

/* HAL_Delay() relies on the SysTick interrupt to advance the HAL tick. */
void SysTick_Handler(void)
{
    HAL_IncTick();
}
