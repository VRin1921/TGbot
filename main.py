import telebot
import requests
import json
import datetime
import base64
import random
import logging
from typing import Dict, List

# Настройки
BOT_TOKEN = "8526469717:AAFSe-ESRsrBc8XWJ5G5pSLsjQXH6dyx354"
GIGACHAT_CLIENT_ID = "019abecb-958e-71da-90a3-a24cc7e0fd01"
GIGACHAT_CLIENT_SECRET = "49184958-5259-499c-9503-b63d0d304fd2"

bot = telebot.TeleBot(BOT_TOKEN)

# Хранилище данных (в памяти)
schedule = {
    "понедельник": ["Математика", "Русский язык", "Физика", "Химия", "Литература", "История"],
    "вторник": ["Алгебра", "Геометрия", "Биология", "География", "Английский", "Физра"],
    "среда": ["Русский язык", "Литература", "История", "Обществознание", "Английский", "Труд"],
    "четверг": ["Физика", "Химия", "Биология", "Информатика", "Математика", "Физра"],
    "пятница": ["История", "География", "Английский", "Музыка", "ИЗО", "ОБЖ"],
    "суббота": ["Литература", "Русский язык", "Математика", "Английский", "Физра", "Классный час"]
}

changes = {}  # Для хранения изменений по датам


# Данные для мини-игры
class GameDB:
    def __init__(self):
        self.users = {}
        self.subjects = [
            {'id': 1, 'name': 'Математика', 'emoji': '➗', 'description': 'Царица наук'},
            {'id': 2, 'name': 'Русский язык', 'emoji': '🔤', 'description': 'Великий и могучий'},
            {'id': 3, 'name': 'География', 'emoji': '🌍', 'description': 'Изучаем мир'},
            {'id': 4, 'name': 'Литература', 'emoji': '📚', 'description': 'Мир книг'}
        ]
        self.questions = {
            1: [
                {'id': 1, 'question': 'Сколько будет 7 × 8?', 'correct': '56', 'wrong': ['54', '58', '64']},
                {'id': 2, 'question': 'Чему равен корень из 169?', 'correct': '13', 'wrong': ['12', '14', '15']},
                {'id': 3, 'question': 'Решите: 45 ÷ 9 = ?', 'correct': '5', 'wrong': ['4', '6', '7']},
            ],
            2: [
                {'id': 1, 'question': 'В каком слове пишется "и" после "ц"?', 'correct': 'Цирк',
                 'wrong': ['Цыпленок', 'Цыган', 'Огурцы']},
                {'id': 2, 'question': 'Выберите правильный вариант:', 'correct': 'Прийти',
                 'wrong': ['Придти', 'Прийти', 'Притти']},
            ],
            3: [
                {'id': 1, 'question': 'Столица Австралии?', 'correct': 'Канберра',
                 'wrong': ['Сидней', 'Мельбурн', 'Перт']},
                {'id': 2, 'question': 'Самая длинная река в мире?', 'correct': 'Нил',
                 'wrong': ['Амазонка', 'Янцзы', 'Миссисипи']},
            ],
            4: [
                {'id': 1, 'question': 'Кто написал "Евгений Онегин"?', 'correct': 'Пушкин',
                 'wrong': ['Лермонтов', 'Гоголь', 'Тургенев']},
                {'id': 2, 'question': 'Автор романа "Преступление и наказание"?', 'correct': 'Достоевский',
                 'wrong': ['Толстой', 'Чехов', 'Гончаров']},
            ]
        }

    def get_user(self, user_id):
        if user_id not in self.users:
            self.users[user_id] = {'rating': 1000, 'grades': [], 'games_played': 0}
        return self.users[user_id]

    def add_grade(self, user_id, subject_id, grade):
        user = self.get_user(user_id)
        user['grades'].append({'subject_id': subject_id, 'grade': grade})
        user['rating'] += 10 if grade == 5 else (5 if grade == 4 else (0 if grade == 3 else -5))
        user['games_played'] += 1

    def get_user_stats(self, user_id):
        user = self.get_user(user_id)
        stats = {}
        for grade in user['grades']:
            subject_id = grade['subject_id']
            if subject_id not in stats:
                stats[subject_id] = {'total': 0, 'count': 0}
            stats[subject_id]['total'] += grade['grade']
            stats[subject_id]['count'] += 1
        return stats

    def get_global_rating(self):
        users_list = []
        for user_id, user_data in self.users.items():
            users_list.append({
                'user_id': user_id,
                'rating': user_data['rating'],
                'games_played': user_data['games_played']
            })
        return sorted(users_list, key=lambda x: x['rating'], reverse=True)


# Создаем базу данных для игры
game_db = GameDB()


class GigaChatAPI:
    def __init__(self, client_id: str, client_secret: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self.access_token = None
        self.token_expires = 0
        self.auth_url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
        self.api_url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"

    def get_access_token(self) -> str:
        """Получает access token используя client_id и client_secret"""
        if self.access_token and datetime.datetime.now().timestamp() < self.token_expires:
            return self.access_token

        credentials = base64.b64encode(
            f"{self.client_id}:{self.client_secret}".encode()
        ).decode()

        headers = {
            'Authorization': f'Basic {credentials}',
            'RqUID': '123456789',
            'Content-Type': 'application/x-www-form-urlencoded'
        }

        payload = {
            'scope': 'GIGACHAT_API_PERS'
        }

        try:
            response = requests.post(
                self.auth_url,
                headers=headers,
                data=payload,
                verify=False
            )

            if response.status_code == 200:
                token_data = response.json()
                self.access_token = token_data['access_token']
                self.token_expires = datetime.datetime.now().timestamp() + 1800
                return self.access_token
            else:
                print(f"Ошибка получения токена: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            print(f"Ошибка при получении токена: {e}")
            return None

    def get_headers(self):
        """Возвращает заголовки для API запросов"""
        token = self.get_access_token()
        if not token:
            return None

        return {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }

    def analyze_message(self, text: str) -> Dict:
        """Анализирует сообщение об изменениях с помощью GigaChat"""
        headers = self.get_headers()
        if not headers:
            return None

        prompt = f"""
        Проанализируй сообщение об изменениях в школьном расписании и верни ответ в формате JSON.

        Сообщение: "{text}"

        Определи:
        1. Тип изменения: "cancel" (отмена урока) или "replace" (замена урока)
        2. Номер урока (1-6)
        3. Новый предмет (для замены)
        4. Дата: "сегодня", "завтра" или день недели ("понедельник", "вторник" и т.д.)

        Примеры:
        - "Сегодня 5 урока не будет" → {{"type": "cancel", "lesson_number": 5, "date": "сегодня"}}
        - "Завтра вместо 2 урока будет физика" → {{"type": "replace", "lesson_number": 2, "new_subject": "Физика", "date": "завтра"}}
        - "В понедельник 3 урока не будет" → {{"type": "cancel", "lesson_number": 3, "date": "понедельник"}}
        - "В пятницу вместо 1 урока будет информатика" → {{"type": "replace", "lesson_number": 1, "new_subject": "Информатика", "date": "пятница"}}

        Верни ТОЛЬКО JSON без дополнительного текста.
        """

        payload = {
            "model": "GigaChat",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": 500
        }

        try:
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                verify=False
            )

            if response.status_code == 200:
                result = response.json()
                content = result['choices'][0]['message']['content']
                content = content.strip()
                if content.startswith('```json'):
                    content = content[7:]
                if content.endswith('```'):
                    content = content[:-3]
                return json.loads(content.strip())
            else:
                print(f"Ошибка GigaChat API: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            print(f"Ошибка при анализе сообщения: {e}")
            return None


# Создаем экземпляр GigaChat API
gigachat = GigaChatAPI(GIGACHAT_CLIENT_ID, GIGACHAT_CLIENT_SECRET)


def get_current_date() -> str:
    """Возвращает текущую дату в формате DD.MM.YYYY"""
    return datetime.datetime.now().strftime("%d.%m.%Y")


def get_day_name(date_str: str = None) -> str:
    """Возвращает русское название дня недели для даты"""
    if not date_str:
        date_str = get_current_date()

    days = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
    date_obj = datetime.datetime.strptime(date_str, "%d.%m.%Y")
    return days[date_obj.weekday()]


def get_date_for_day(day: str) -> str:
    """Возвращает дату для указанного дня ('сегодня', 'завтра' или день недели)"""
    today = datetime.datetime.now()

    if day == "сегодня":
        return today.strftime("%d.%m.%Y")
    elif day == "завтра":
        tomorrow = today + datetime.timedelta(days=1)
        return tomorrow.strftime("%d.%m.%Y")
    else:
        # Для дней недели находим ближайший такой день
        days_map = {
            "понедельник": 0, "вторник": 1, "среда": 2,
            "четверг": 3, "пятница": 4, "суббота": 5
        }
        if day in days_map:
            target_day = days_map[day]
            current_day = today.weekday()
            days_ahead = target_day - current_day
            if days_ahead <= 0:
                days_ahead += 7
            target_date = today + datetime.timedelta(days=days_ahead)
            return target_date.strftime("%d.%m.%Y")

    return get_current_date()


def apply_changes(day_schedule: List[str], changes_list: List[Dict]) -> List[str]:
    """Применяет изменения к расписанию дня"""
    updated_schedule = day_schedule.copy()

    for change in changes_list:
        if change.get("type") == "cancel":
            lesson_num = change.get("lesson_number", 1) - 1
            if 0 <= lesson_num < len(updated_schedule):
                updated_schedule[lesson_num] = "❌ ОТМЕНЕН"

        elif change.get("type") == "replace":
            lesson_num = change.get("lesson_number", 1) - 1
            new_subject = change.get("new_subject", "ЗАМЕНА")
            if 0 <= lesson_num < len(updated_schedule):
                updated_schedule[lesson_num] = new_subject

    return updated_schedule


def get_final_schedule(day: str) -> List[str]:
    """Возвращает итоговое расписание с учетом всех изменений"""
    date_str = get_date_for_day(day)
    day_of_week = get_day_name(date_str)

    if day_of_week == "воскресенье":
        return []

    base_schedule = schedule.get(day_of_week, []).copy()

    if date_str in changes:
        base_schedule = apply_changes(base_schedule, changes[date_str])

    return base_schedule


def create_main_keyboard():
    """Создает основную клавиатуру с расписанием"""
    markup = telebot.types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    buttons = [
        telebot.types.KeyboardButton('📅 Сегодня'),
        telebot.types.KeyboardButton('📅 Завтра'),
        telebot.types.KeyboardButton('📅 Понедельник'),
        telebot.types.KeyboardButton('📅 Вторник'),
        telebot.types.KeyboardButton('📅 Среда'),
        telebot.types.KeyboardButton('📅 Четверг'),
        telebot.types.KeyboardButton('📅 Пятница'),
        telebot.types.KeyboardButton('📅 Суббота'),
        telebot.types.KeyboardButton('📋 Вся неделя'),
        telebot.types.KeyboardButton('🎮 Играть')
    ]
    markup.add(*buttons)
    return markup


def create_game_keyboard():
    """Создает клавиатуру для игры (только кнопка Назад)"""
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(telebot.types.KeyboardButton('⬅️ Назад'))
    return markup


# Функции для мини-игры
def create_game_inline_keyboard():
    """Создает инлайн-клавиатуру для игры"""
    markup = telebot.types.InlineKeyboardMarkup(row_width=2)

    buttons = []
    for subject in game_db.subjects:
        buttons.append(telebot.types.InlineKeyboardButton(
            f"{subject['emoji']} {subject['name']}",
            callback_data=f"game_class_{subject['id']}"
        ))

    # Распределяем кнопки по 2 в ряд
    for i in range(0, len(buttons), 2):
        if i + 1 < len(buttons):
            markup.add(buttons[i], buttons[i + 1])
        else:
            markup.add(buttons[i])

    markup.add(telebot.types.InlineKeyboardButton("📊 Мой рейтинг", callback_data="game_rating"))
    markup.add(telebot.types.InlineKeyboardButton("🚪 В главное меню", callback_data="game_main_menu"))

    return markup


def create_lesson_inline_keyboard(subject_id):
    """Создает инлайн-клавиатуру для урока"""
    markup = telebot.types.InlineKeyboardMarkup()
    markup.add(telebot.types.InlineKeyboardButton(
        "✏️ Начать урок",
        callback_data=f"game_start_lesson_{subject_id}"
    ))
    markup.add(telebot.types.InlineKeyboardButton(
        "🚪 В коридор",
        callback_data="game_corridor"
    ))
    return markup


def create_answer_inline_keyboard(answers, subject_id):
    """Создает инлайн-клавиатуру с вариантами ответов"""
    markup = telebot.types.InlineKeyboardMarkup(row_width=2)

    buttons = []
    for answer in answers:
        buttons.append(telebot.types.InlineKeyboardButton(
            answer,
            callback_data=f"game_answer_{answer}_{subject_id}"
        ))

    # Распределяем кнопки по 2 в ряд
    for i in range(0, len(buttons), 2):
        if i + 1 < len(buttons):
            markup.add(buttons[i], buttons[i + 1])
        else:
            markup.add(buttons[i])

    return markup


def create_after_lesson_inline_keyboard(subject_id):
    """Создает инлайн-клавиатуру после ответа на вопрос"""
    markup = telebot.types.InlineKeyboardMarkup()
    markup.add(telebot.types.InlineKeyboardButton(
        "➡️ Следующий вопрос",
        callback_data=f"game_start_lesson_{subject_id}"
    ))
    markup.add(telebot.types.InlineKeyboardButton(
        "🚪 В коридор",
        callback_data="game_corridor"
    ))
    return markup


@bot.message_handler(commands=['start'])
def start_command(message):
    welcome_text = """
    🎓 Привет! Я твой ИИ-помощник по расписанию!

    📅 Используй кнопки ниже для просмотра расписания
    ✏️ Чтобы внести изменения, напиши сообщение как классный руководитель
    🎮 Играй в учебную игру для проверки знаний
    """
    markup = create_main_keyboard()
    bot.send_message(message.chat.id, welcome_text, reply_markup=markup)


@bot.message_handler(commands=['game'])
def game_command(message):
    """Запуск мини-игры"""
    start_game(message)


def start_game(message):
    """Начало игры с измененной клавиатурой"""
    welcome_text = "🎒 Добро пожаловать в школу!\n\n🏫 Вы в школьном коридоре. Выберите кабинет для урока:"

    # Меняем клавиатуру на игровую (только кнопка Назад)
    game_markup = create_game_keyboard()
    inline_markup = create_game_inline_keyboard()

    bot.send_message(message.chat.id, welcome_text, reply_markup=game_markup)
    bot.send_message(message.chat.id, "Выберите предмет:", reply_markup=inline_markup)


def return_to_main_menu(message):
    """Возврат в главное меню с основной клавиатурой"""
    main_markup = create_main_keyboard()
    bot.send_message(message.chat.id, "🏠 Возвращаемся в главное меню...", reply_markup=main_markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith('game_'))
def handle_game_callback(call):
    """Обработчик callback'ов игры"""
    try:
        if call.data == "game_corridor":
            show_game_corridor(call)
        elif call.data == "game_rating":
            show_game_rating(call)
        elif call.data == "game_main_menu":
            # Возвращаем основную клавиатуру
            return_to_main_menu(call.message)
            bot.answer_callback_query(call.id, "Возвращаемся в главное меню")
        elif call.data.startswith("game_class_"):
            subject_id = int(call.data.split("_")[2])
            enter_classroom(call, subject_id)
        elif call.data.startswith("game_start_lesson_"):
            subject_id = int(call.data.split("_")[3])
            start_lesson(call, subject_id)
        elif call.data.startswith("game_answer_"):
            handle_game_answer(call)
    except Exception as e:
        print(f"Ошибка в обработчике игры: {e}")
        bot.answer_callback_query(call.id, "Произошла ошибка, попробуйте еще раз")


def show_game_corridor(call):
    """Показывает коридор с кабинетами"""
    text = "🏫 Вы в школьном коридоре. Выберите кабинет:"
    markup = create_game_inline_keyboard()
    bot.edit_message_text(
        text,
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup
    )


def enter_classroom(call, subject_id):
    """Вход в кабинет"""
    subject = next((s for s in game_db.subjects if s['id'] == subject_id), None)
    if not subject:
        bot.answer_callback_query(call.id, "Кабинет не найден")
        return

    text = f"{subject['emoji']} Кабинет {subject['name']}\n\n{subject['description']}"
    markup = create_lesson_inline_keyboard(subject_id)
    bot.edit_message_text(
        text,
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup
    )


def start_lesson(call, subject_id):
    """Начало урока"""
    questions = game_db.questions.get(subject_id, [])
    if not questions:
        bot.edit_message_text(
            "❌ Вопросы по этому предмету пока не готовы!",
            call.message.chat.id,
            call.message.message_id
        )
        return

    question = random.choice(questions)
    subject = next((s for s in game_db.subjects if s['id'] == subject_id), None)

    # Сохраняем правильный ответ в данных пользователя
    bot.set_state(call.from_user.id, {
        'correct_answer': question['correct'],
        'subject_id': subject_id
    }, call.message.chat.id)

    answers = [question['correct']] + question['wrong']
    random.shuffle(answers)

    text = f"{subject['emoji']} {subject['name']}\n\n📝 {question['question']}"
    markup = create_answer_inline_keyboard(answers, subject_id)

    bot.edit_message_text(
        text,
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup
    )


def handle_game_answer(call):
    """Обработка ответа пользователя"""
    try:
        user_answer = call.data.split('_')[2]
        subject_id = int(call.data.split('_')[3])

        # Получаем сохраненный правильный ответ
        user_data = bot.get_state(call.from_user.id, call.message.chat.id)
        if not user_data or 'correct_answer' not in user_data:
            bot.answer_callback_query(call.id, "Ошибка: данные вопроса утеряны")
            return

        correct_answer = user_data['correct_answer']
        is_correct = user_answer == correct_answer

        # Определяем оценку
        if is_correct:
            grade = random.choice([4, 5, 5])
        else:
            grade = random.choice([2, 3, 3])

        # Сохраняем результат
        game_db.add_grade(call.from_user.id, subject_id, grade)

        subject = next((s for s in game_db.subjects if s['id'] == subject_id), None)
        grade_emoji = "🎉" if grade == 5 else "👍" if grade == 4 else "😐" if grade == 3 else "😔"

        if is_correct:
            message = f"{subject['emoji']} {subject['name']}\n\n{grade_emoji} Правильно! Оценка: {grade}"
        else:
            message = f"{subject['emoji']} {subject['name']}\n\n{grade_emoji} Неправильно. Оценка: {grade}\n💡 Правильный ответ: {correct_answer}"

        markup = create_after_lesson_inline_keyboard(subject_id)

        bot.edit_message_text(
            message,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=markup
        )

    except Exception as e:
        print(f"Ошибка при обработке ответа: {e}")
        bot.answer_callback_query(call.id, "Произошла ошибка")


def show_game_rating(call):
    """Показывает рейтинг пользователя"""
    user_id = call.from_user.id
    user = game_db.get_user(user_id)
    stats = game_db.get_user_stats(user_id)

    message = f"📊 Ваш рейтинг: {user['rating']:.0f}\n🎮 Уроков пройдено: {user['games_played']}\n\n"

    for subject in game_db.subjects:
        if subject['id'] in stats:
            avg_grade = stats[subject['id']]['total'] / stats[subject['id']]['count']
            message += f"{subject['emoji']} {subject['name']}: {avg_grade:.1f}\n"
        else:
            message += f"{subject['emoji']} {subject['name']}: —\n"

    markup = telebot.types.InlineKeyboardMarkup()
    markup.add(telebot.types.InlineKeyboardButton("🏫 В коридор", callback_data="game_corridor"))

    bot.edit_message_text(
        message,
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup
    )


# Обработчик кнопки "Назад"
@bot.message_handler(func=lambda message: message.text == '⬅️ Назад')
def handle_back_button(message):
    """Обработка кнопки Назад в игре"""
    return_to_main_menu(message)


# Остальные функции основного бота (расписание) остаются без изменений
@bot.message_handler(commands=['today'])
def today_command(message):
    show_schedule(message, "сегодня")


@bot.message_handler(commands=['tomorrow'])
def tomorrow_command(message):
    show_schedule(message, "завтра")


@bot.message_handler(commands=['week'])
def week_command(message):
    week_text = "📅 Расписание на неделю:\n\n"

    for day, lessons in schedule.items():
        day_schedule = get_final_schedule(day)
        week_text += f"**{day.upper()}**\n"
        for i, lesson in enumerate(day_schedule, 1):
            week_text += f"{i}. {lesson}\n"
        week_text += "\n"

    bot.send_message(message.chat.id, week_text, parse_mode='Markdown')


def show_schedule(message, day: str):
    """Показывает расписание для указанного дня"""
    day_schedule = get_final_schedule(day)

    date_str = get_date_for_day(day)
    day_name = get_day_name(date_str)

    if day_name == "воскресенье":
        bot.send_message(message.chat.id, "📅 Сегодня воскресенье - отдыхаем! 🎉")
        return

    if not day_schedule:
        bot.send_message(message.chat.id, f"Расписание на {day} не найдено")
        return

    if day in ['сегодня', 'завтра']:
        schedule_text = f"📅 Расписание на {day} ({day_name}):\n\n"
    else:
        schedule_text = f"📅 Расписание на {day}:\n\n"

    for i, lesson in enumerate(day_schedule, 1):
        schedule_text += f"{i}. {lesson}\n"

    if date_str in changes:
        schedule_text += f"\nℹ️ Есть изменения в расписании"

    bot.send_message(message.chat.id, schedule_text)


@bot.message_handler(content_types=['text'])
def handle_text(message):
    text = message.text.replace('📅', '').replace('📋', '').replace('🎮', '').strip().lower()

    # Обработка кнопок расписания
    if text in ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'сегодня', 'завтра']:
        show_schedule(message, text)
        return
    elif text == 'вся неделя':
        week_command(message)
        return
    elif text == 'играть':
        start_game(message)
        return

    # Все остальные сообщения анализируем как изменения в расписании
    process_schedule_change(message, message.text)


def process_schedule_change(message, text: str):
    """Обрабатывает сообщение об изменениях с помощью GigaChat"""
    bot.send_message(message.chat.id, "🔍 Анализирую изменения...")

    analysis = gigachat.analyze_message(text)

    if not analysis:
        analysis = simple_parse_change(text)

    if analysis:
        apply_schedule_change(analysis)
        bot.send_message(message.chat.id, "✅ Изменения применены к расписанию!")

        date_key = analysis.get("date", "сегодня")
        show_schedule(message, date_key)
    else:
        bot.send_message(message.chat.id, "❌ Не удалось распознать изменения. Попробуй сформулировать иначе")


def simple_parse_change(text: str) -> Dict:
    """Простой парсинг изменений без GigaChat"""
    text = text.lower()

    # Определяем дату (может быть "сегодня", "завтра" или день недели)
    date = "сегодня"  # по умолчанию

    # Сначала проверяем дни недели
    days_mapping = {
        'понедельник': 'понедельник',
        'вторник': 'вторник',
        'среду': 'среда', 'среда': 'среда',
        'четверг': 'четверг',
        'пятницу': 'пятница', 'пятница': 'пятница',
        'субботу': 'суббота', 'суббота': 'суббота'
    }

    for day_keyword, day_name in days_mapping.items():
        if day_keyword in text:
            date = day_name
            break
    else:
        # Если день недели не найден, проверяем "завтра"
        if any(word in text for word in ['завтра', 'послезавтра']):
            date = "завтра"

    # Ищем номер урока
    lesson_number = None
    words = text.split()
    for i, word in enumerate(words):
        if word.isdigit() and 1 <= int(word) <= 6:
            lesson_number = int(word)
            break

    # Если номер не найден, ищем текстом
    if not lesson_number:
        number_words = {
            'первого': 1, 'первый': 1, '1-го': 1,
            'второго': 2, 'второй': 2, '2-го': 2,
            'третьего': 3, 'третий': 3, '3-го': 3,
            'четвертого': 4, 'четвертый': 4, '4-го': 4,
            'пятого': 5, 'пятый': 5, '5-го': 5,
            'шестого': 6, 'шестой': 6, '6-го': 6
        }
        for word, num in number_words.items():
            if word in text:
                lesson_number = num
                break

    # Определяем тип изменения
    if any(phrase in text for phrase in ['не будет', 'отмен', 'отмена', 'отменить', 'убрать', 'убираем']):
        if lesson_number:
            return {
                "type": "cancel",
                "lesson_number": lesson_number,
                "date": date
            }

    # Замена урока
    if any(phrase in text for phrase in ['вместо', 'замен', 'будет', 'меняем']):
        if lesson_number:
            # Пытаемся найти новый предмет
            subjects = ['математика', 'русский', 'физика', 'химия', 'литература', 'история',
                        'алгебра', 'геометрия', 'биология', 'география', 'английский', 'физра',
                        'обществознание', 'информатика', 'музыка', 'изо', 'обж', 'труд']

            new_subject = None
            for subject in subjects:
                if subject in text:
                    new_subject = subject
                    break

            if new_subject:
                return {
                    "type": "replace",
                    "lesson_number": lesson_number,
                    "new_subject": new_subject.title(),
                    "date": date
                }

    return None


def apply_schedule_change(change: Dict):
    """Применяет изменение к расписанию"""
    date_key = change.get("date", "сегодня")

    # Преобразуем любой день (сегодня, завтра, понедельник) в конкретную дату
    actual_date = get_date_for_day(date_key)

    if actual_date not in changes:
        changes[actual_date] = []

    changes[actual_date].append(change)


# Запуск бота
if __name__ == "__main__":
    print("Бот запущен...")
    bot.polling(none_stop=True)