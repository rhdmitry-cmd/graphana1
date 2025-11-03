#!/usr/bin/env python3
"""
Скрипт для генерации произвольных чисел и отправки результатов в Loki
"""

import json
import random
import time
import sys
from datetime import datetime
from typing import List, Dict, Any

try:
    import requests
except ImportError:
    print("Ошибка: библиотека 'requests' не установлена")
    print("Установите её командой: pip3 install requests")
    sys.exit(1)


class LokiLogger:
    """Класс для отправки логов в Loki"""
    
    def __init__(self, loki_url: str = "http://localhost:3100"):
        self.loki_url = loki_url.rstrip('/')
        self.push_endpoint = f"{self.loki_url}/loki/api/v1/push"
    
    def send_log(self, message: str, labels: Dict[str, str] = None, timestamp_ns: int = None):
        """
        Отправляет один лог в Loki
        
        Args:
            message: Текст лога
            labels: Словарь с метками (labels) для Loki
            timestamp_ns: Временная метка в наносекундах (если None, используется текущее время)
        """
        if labels is None:
            labels = {}
        
        if timestamp_ns is None:
            timestamp_ns = int(time.time() * 1_000_000_000)
        
        payload = {
            "streams": [
                {
                    "stream": labels,
                    "values": [
                        [str(timestamp_ns), str(message)]
                    ]
                }
            ]
        }
        
        try:
            response = requests.post(
                self.push_endpoint,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=5
            )
            response.raise_for_status()
            return True, response.status_code
        except requests.exceptions.RequestException as e:
            return False, str(e)
    
    def send_batch(self, logs: List[Dict[str, Any]]):
        """
        Отправляет несколько логов одной партией
        
        Args:
            logs: Список словарей с ключами 'message', 'labels', 'timestamp_ns'
        """
        streams = {}
        
        for log in logs:
            labels = log.get('labels', {})
            message = log.get('message', '')
            timestamp_ns = log.get('timestamp_ns', int(time.time() * 1_000_000_000))
            
            # Группируем логи по меткам для более эффективной отправки
            label_key = json.dumps(labels, sort_keys=True)
            
            if label_key not in streams:
                streams[label_key] = {
                    'stream': labels,
                    'values': []
                }
            
            streams[label_key]['values'].append([str(timestamp_ns), str(message)])
        
        payload = {
            "streams": list(streams.values())
        }
        
        try:
            response = requests.post(
                self.push_endpoint,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            response.raise_for_status()
            return True, response.status_code
        except requests.exceptions.RequestException as e:
            return False, str(e)


def generate_numbers(count: int = 100, min_value: int = 1, max_value: int = 1000) -> List[float]:
    """
    Генерирует произвольные числа
    
    Args:
        count: Количество чисел для генерации
        min_value: Минимальное значение
        max_value: Максимальное значение
    
    Returns:
        Список сгенерированных чисел
    """
    numbers = []
    for _ in range(count):
        # Генерируем случайное число (может быть целым или с плавающей точкой)
        if random.choice([True, False]):
            num = random.randint(min_value, max_value)
        else:
            num = random.uniform(min_value, max_value)
        numbers.append(num)
    
    return numbers


def main():
    """Основная функция"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Генерация произвольных чисел и отправка в Loki')
    parser.add_argument('-c', '--count', type=int, default=100, help='Количество чисел (по умолчанию: 100)')
    parser.add_argument('--min', type=float, default=1, help='Минимальное значение (по умолчанию: 1)')
    parser.add_argument('--max', type=float, default=1000, help='Максимальное значение (по умолчанию: 1000)')
    parser.add_argument('--loki-url', type=str, default='http://localhost:3100', 
                       help='URL Loki (по умолчанию: http://localhost:3100)')
    parser.add_argument('--batch', action='store_true', 
                       help='Отправлять все логи одной партией (быстрее)')
    parser.add_argument('--interval', type=float, default=0, 
                       help='Интервал между отправками в секундах (по умолчанию: 0)')
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("Генерация произвольных чисел и отправка в Loki")
    print("=" * 60)
    print(f"Количество чисел: {args.count}")
    print(f"Диапазон: {args.min} - {args.max}")
    print(f"Loki URL: {args.loki_url}")
    print(f"Режим отправки: {'Партиями' if args.batch else 'По одному'}")
    print()
    
    # Генерируем числа
    print("Генерация чисел...")
    numbers = generate_numbers(args.count, int(args.min), int(args.max))
    
    # Вычисляем статистику
    total = sum(numbers)
    average = total / len(numbers)
    minimum = min(numbers)
    maximum = max(numbers)
    
    print(f"✓ Сгенерировано {len(numbers)} чисел")
    print(f"  Сумма: {total:.2f}")
    print(f"  Среднее: {average:.2f}")
    print(f"  Минимум: {minimum:.2f}")
    print(f"  Максимум: {maximum:.2f}")
    print()
    
    # Инициализируем Loki logger
    loki = LokiLogger(args.loki_url)
    
    # Подготавливаем метки для логов
    labels = {
        "app": "number-generator",
        "type": "calculation",
        "environment": "development"
    }
    
    print("Отправка логов в Loki...")
    sent = 0
    failed = 0
    start_time = time.time()
    
    if args.batch:
        # Отправляем все логи одной партией
        logs = []
        base_timestamp = int(time.time() * 1_000_000_000)
        
        # Добавляем статистику
        stats_message = (
            f"СТАТИСТИКА: Сгенерировано {len(numbers)} чисел | "
            f"Сумма: {total:.2f} | Среднее: {average:.2f} | "
            f"Мин: {minimum:.2f} | Макс: {maximum:.2f}"
        )
        logs.append({
            'message': stats_message,
            'labels': {**labels, 'level': 'INFO', 'category': 'statistics'},
            'timestamp_ns': base_timestamp
        })
        
        # Добавляем каждое число
        for i, num in enumerate(numbers):
            message = f"Сгенерировано число #{i+1}: {num:.6f}"
            log_labels = {
                **labels,
                'level': 'INFO',
                'category': 'number',
                'number_index': str(i + 1)
            }
            logs.append({
                'message': message,
                'labels': log_labels,
                'timestamp_ns': base_timestamp + i * 1_000_000  # Небольшое смещение для упорядочивания
            })
        
        success, result = loki.send_batch(logs)
        if success:
            sent = len(logs)
            print(f"✓ Успешно отправлено {sent} логов одной партией (HTTP {result})")
        else:
            failed = len(logs)
            print(f"✗ Ошибка отправки партии: {result}")
    
    else:
        # Отправляем логи по одному
        # Сначала отправляем статистику
        stats_message = (
            f"СТАТИСТИКА: Сгенерировано {len(numbers)} чисел | "
            f"Сумма: {total:.2f} | Среднее: {average:.2f} | "
            f"Мин: {minimum:.2f} | Макс: {maximum:.2f}"
        )
        success, result = loki.send_log(
            stats_message,
            labels={**labels, 'level': 'INFO', 'category': 'statistics'}
        )
        
        if success:
            sent += 1
            if args.count <= 10 or sent == 1:
                print(f"  [{sent}] Статистика отправлена (HTTP {result})")
        else:
            failed += 1
            print(f"  [✗] Ошибка отправки статистики: {result}")
        
        if args.interval > 0:
            time.sleep(args.interval)
        
        # Отправляем каждое число
        for i, num in enumerate(numbers):
            message = f"Сгенерировано число #{i+1}: {num:.6f}"
            log_labels = {
                **labels,
                'level': 'INFO',
                'category': 'number',
                'number_index': str(i + 1)
            }
            
            success, result = loki.send_log(message, labels=log_labels)
            
            if success:
                sent += 1
                if args.count <= 20 or (i + 1) % 10 == 0 or i == 0:
                    print(f"  [{i+1}/{args.count}] Лог отправлен (HTTP {result})")
            else:
                failed += 1
                print(f"  [✗] Ошибка отправки лога #{i+1}: {result}")
            
            if args.interval > 0 and i < args.count - 1:
                time.sleep(args.interval)
    
    elapsed_time = time.time() - start_time
    
    print()
    print("=" * 60)
    print("РЕЗУЛЬТАТЫ")
    print("=" * 60)
    print(f"Успешно отправлено: {sent}")
    print(f"Ошибок: {failed}")
    print(f"Время выполнения: {elapsed_time:.2f} сек")
    print()
    print("Проверьте логи в Grafana:")
    print("  Explore -> Loki -> Query: {app=\"number-generator\"}")
    print("  или: {app=\"number-generator\", category=\"statistics\"}")
    print("  или: {app=\"number-generator\", category=\"number\"}")
    print("=" * 60)


if __name__ == "__main__":
    main()
