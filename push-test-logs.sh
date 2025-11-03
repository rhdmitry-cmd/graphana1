#!/bin/bash

# Скрипт для отправки тестовых логов в Loki
# Использование: ./push-test-logs.sh [количество сообщений] [интервал в секундах]

LOKI_URL="${LOKI_URL:-http://localhost:3100}"
MESSAGES_COUNT="${1:-50}"
INTERVAL="${2:-1}"

echo "Отправка тестовых логов в Loki..."
echo "URL: $LOKI_URL"
echo "Количество сообщений: $MESSAGES_COUNT"
echo "Интервал: ${INTERVAL} сек"
echo ""

# Массивы для генерации разнообразных логов
LEVELS=("INFO" "WARN" "ERROR" "DEBUG")
SERVICES=("web-server" "api-server" "database" "cache" "auth-service")
ENVIRONMENTS=("production" "staging" "development")
USERS=("alice" "bob" "charlie" "diana" "eve")

MESSAGES=(
    "Request received: GET /api/users"
    "User authentication successful"
    "Database query executed in 45ms"
    "Cache hit for key: session_12345"
    "Failed to connect to external service"
    "Transaction committed successfully"
    "Rate limit exceeded for IP: 192.168.1.100"
    "File uploaded: document.pdf (2.5 MB)"
    "Session expired, redirecting to login"
    "Health check passed"
    "Memory usage: 75%"
    "Configuration reloaded"
    "Backup completed successfully"
    "Invalid token received"
    "Connection pool exhausted"
)

get_random_element() {
    local arr=("$@")
    echo "${arr[$RANDOM % ${#arr[@]}]}"
}

generate_log_line() {
    local timestamp=$(date +%s)000000000  # наносекунды
    local level=$(get_random_element "${LEVELS[@]}")
    local service=$(get_random_element "${SERVICES[@]}")
    local environment=$(get_random_element "${ENVIRONMENTS[@]}")
    local user=$(get_random_element "${USERS[@]}")
    local message=$(get_random_element "${MESSAGES[@]}")
    
    # Добавляем некоторые специфичные сообщения
    case $level in
        "ERROR")
            message="ERROR: Failed to process request from user $user - $message"
            ;;
        "WARN")
            message="WARNING: Performance degradation detected in $service - $message"
            ;;
        "INFO")
            message="[$service] $message - user: $user"
            ;;
    esac
    
    # Формируем метки Loki в формате LogQL
    local labels="{\"level\":\"$level\",\"service\":\"$service\",\"environment\":\"$environment\",\"host\":\"host-$(($RANDOM % 10))\"}"
    
    # Формируем JSON для Loki API
    cat <<EOF
{
  "streams": [
    {
      "stream": $labels,
      "values": [
        ["$timestamp", "$message"]
      ]
    }
  ]
}
EOF
}

# Отправка логов
sent=0
failed=0

for i in $(seq 1 $MESSAGES_COUNT); do
    log_data=$(generate_log_line)
    
    response=$(curl -s -w "\n%{http_code}" -X POST "$LOKI_URL/loki/api/v1/push" \
        -H "Content-Type: application/json" \
        -d "$log_data")
    
    http_code=$(echo "$response" | tail -n1)
    body=$(echo "$response" | sed '$d')
    
    if [ "$http_code" == "204" ]; then
        sent=$((sent + 1))
        if [ $((i % 10)) -eq 0 ] || [ $i -eq 1 ]; then
            echo "[$i/$MESSAGES_COUNT] Лог отправлен (HTTP $http_code)"
        fi
    else
        failed=$((failed + 1))
        echo "[$i/$MESSAGES_COUNT] Ошибка отправки (HTTP $http_code): $body"
    fi
    
    if [ $i -lt $MESSAGES_COUNT ] && [ "$INTERVAL" != "0" ]; then
        sleep "$INTERVAL"
    fi
done

echo ""
echo "=================================="
echo "Отправка завершена!"
echo "Успешно отправлено: $sent"
echo "Ошибок: $failed"
echo ""
echo "Проверьте логи в Grafana:"
echo "  Explore -> Loki -> Query: {service=~\".+\"}"
echo "  или: {level=\"ERROR\"}"
echo "=================================="
