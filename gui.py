import sys
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QTextEdit, QLabel, QMessageBox, QGridLayout, QFrame, QListWidget, QListWidgetItem, QTabWidget
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from client import Client

class Wordle(QMainWindow):
    def __init__(self):
        super().__init__()
        self.thread1 = None
        self.username = None
        self.room_id = None
        self.opp = None
        self.game_started = False
        self.secret_word_was_set = False
        self.current_turn = False
        self.word_length = 5
        self.guesses = []
        self.main_ui()

    def main_ui(self):
        self.setWindowTitle("Wordle")
        self.setGeometry(100,100,900,700)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        conn_layout = QHBoxLayout()
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Введите ваш никнейм")
        self.conn_btn = QPushButton("Подключиться")
        self.conn_btn.clicked.connect(self.connect_to_serv)

        conn_layout.addWidget(QLabel("Никнейм:"))
        conn_layout.addWidget(self.username_input)
        conn_layout.addWidget(self.conn_btn)
        conn_layout.addStretch()

        self.tabs = QTabWidget()

        self.rooms = QWidget()
        self.rooms_ui()

        self.game = QWidget()
        self.game_ui()
        
        self.tabs.addTab(self.rooms, "Комнаты")
        self.tabs.addTab(self.game, "Игра")

        self.info_label = QLabel("Подключитесь к серверу")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.info_label.setStyleSheet("font-weight: bold; font-size: 14px; padding: 10px;")

        layout.addLayout(conn_layout)
        layout.addWidget(self.info_label)
        layout.addWidget(self.tabs)

        self.tabs.setTabEnabled(1, False)
        self.update_board()
    
    def rooms_ui(self):
        layout = QVBoxLayout(self.rooms)

        rooms_btn_layout = QHBoxLayout()

        self.update_btn = QPushButton("Обновить")
        self.update_btn.clicked.connect(self.update_rooms)

        self.join_btn = QPushButton("Войти")
        self.join_btn.clicked.connect(self.join_room)

        self.leave_btn = QPushButton("Покинуть комнату")
        self.leave_btn.clicked.connect(self.leave_room)

        rooms_btn_layout.addWidget(self.update_btn)
        rooms_btn_layout.addWidget(self.join_btn)
        rooms_btn_layout.addWidget(self.leave_btn)
        rooms_btn_layout.addStretch()

        layout.addWidget(QLabel("Доступные комнаты:"))
        self.rooms_list = QListWidget()
        self.rooms_list.itemDoubleClicked.connect(self.join_room)
        self.rooms_list.itemSelectionChanged.connect(self.update_room_info)

        layout.addLayout(rooms_btn_layout)
        layout.addWidget(self.rooms_list)

        self.update_btn.setEnabled(False)
        self.join_btn.setEnabled(False)
        self.leave_btn.setEnabled(False)
    
    def game_ui(self):
        layout = QVBoxLayout(self.game)

        self.board_frame = QFrame()
        self.board_frame.setFrameStyle(QFrame.Shape.Box)
        self.board_layout = QGridLayout(self.board_frame)
        self.board_layout.setSpacing(5)

        input_layout = QHBoxLayout()
        self.word_input = QLineEdit()
        self.word_input.setPlaceholderText("Введите слово")
        self.word_input.setMaxLength(self.word_length)
        self.word_input.textChanged.connect(self.word_input_changed)

        self.guess_btn = QPushButton("Сделать ход")
        self.guess_btn.clicked.connect(self.make_guess)
        self.guess_btn.setEnabled(False)

        self.set_secret_word_btn = QPushButton("Установить секретное слово")
        self.set_secret_word_btn.clicked.connect(self.set_secret_word)
        self.set_secret_word_btn.setEnabled(False)

        input_layout.addWidget(QLabel("Слово:"))
        input_layout.addWidget(self.word_input)
        input_layout.addWidget(self.guess_btn)
        input_layout.addWidget(self.set_secret_word_btn)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)

        layout.addWidget(self.board_frame)
        layout.addLayout(input_layout)
        layout.addWidget(QLabel("Лог игры:"))
        layout.addWidget(self.log_text)
    
    def connect_to_serv(self):
        username = self.username_input.text().strip()
        if not username:
            QMessageBox.warning(self, "Ошибка", "Введите никнейм")
            return

        self.username = username

        self.thread1 = Client()
        self.thread1.msg_received.connect(self.handle_serv_msg)
        self.thread1.conn_lost.connect(self.handle_conn_lost)

        success, msg = self.thread1.connect_to_serv(username)

        if success:
            self.log_msg(f"Подключено к серверу")
            self.conn_btn.setEnabled(False)
            self.username_input.setEnabled(False)
            self.update_btn.setEnabled(True)
            self.info_label.setText("Подключен к серверу")
            
            self.thread1.send_msg('get_rooms')
        else:
            QMessageBox.critical(self, "Ошибка подключения", msg)
    
    def word_input_changed(self, text):
        upper = text.upper()
        if text != upper:
            self.word_input.blockSignals(True)
            self.word_input.setText(upper)
            self.word_input.blockSignals(False)
    
    def make_guess(self):
        word = self.word_input.text().strip().upper()

        if len(word) != self.word_length:
            QMessageBox.warning(self, "Ошибка", f"Секретное слово должно состоять из 5 букв")
            return
        
        if not word.isalpha():
            QMessageBox.warning(self, "Ошибка", "Слово должно состоять только из букв")
            return

        if self.thread1:
            self.thread1.send_msg('make_guess', word)
            self.word_input.clear()
    
    def set_secret_word(self):
        word = self.word_input.text().strip().upper()

        if len(word) != self.word_length:
            QMessageBox.warning(self, "Ошибка", f"Секретное слово должно состоять из 5 букв")
            return
        
        if not word.isalpha():
            QMessageBox.warning(self, "Ошибка", "Слово должно состоять только из букв")
            return

        if self.thread1:
            self.thread1.send_msg('set_secret_word', word)
            self.set_secret_word_btn.setEnabled(False)
            self.word_input.clear()
            self.log_msg(f"Вы установили секретное слово: {word}")
    
    def update_rooms(self):
        if self.thread1:
            self.thread1.send_msg('get_rooms')
    
    def join_room(self):
        current_item = self.rooms_list.currentItem()
        if current_item:
            room_id = current_item.data(Qt.ItemDataRole.UserRole)
            self.room_id = room_id 
            self.thread1.send_msg('join_room', room_id)
    
    def leave_room(self):
        if self.room_id:
            self.thread1.send_msg('leave_room')
    
    def handle_serv_msg(self, msg):
        msg_type = msg.get('type')

        if msg_type == 'rooms_list':
            self.update_rooms_list(msg['data'])
        
        elif msg_type == 'room_joined':
            room_info = msg['data']
            self.room_id = room_info['room_id']
            self.log_msg(f"Присоединились к комнате {room_info['room_name']}")

            self.info_label.setText(
                f"Комната: {room_info.get('room_name','')} | Игроков: {room_info.get('player_count',0)}/{room_info.get('max_players',2)}"
            )

            self.tabs.setTabEnabled(1, True)
            self.tabs.setCurrentIndex(1)

            if len(room_info['players']) == 2:
                self.set_secret_word_btn.setEnabled(True)
                self.log_msg("Все игроки присоединились, теперь можно установить секретное слово")
        
        elif msg_type == 'room_updated':
            room_info = msg['data']
            
            if self.room_id == room_info['room_id']:
                self.info_label.setText(
                    f"Комната: {room_info.get('room_name','')} | Игроков: {room_info.get('player_count',0)}/{room_info.get('max_players',2)}"
                )

                self.tabs.setTabEnabled(1, True)
                self.tabs.setCurrentIndex(1)

                if len(room_info['players']) == 2:
                    self.set_secret_word_btn.setEnabled(True)
                    self.log_msg("Все игроки присоединились, теперь можно установить секретное слово")
        
        elif msg_type == 'player_left':
            data = msg['data']
            self.log_msg(f"{data['username']} покинул комнату")
        
        elif msg_type == 'room_left':
            self.log_msg("Вы вышли из конмнаты")
            self.room_id = None
            self.opp = None
            self.game_started = False
            self.info_label.setText("Подключено к серверу")
            self.tabs.setTabEnabled(1, False)
            self.tabs.setCurrentIndex(0)
            self.set_secret_word_btn.setEnabled(False)
            self.guess_btn.setEnabled(False)
            self.guesses = []
            self.update_board()

        elif msg_type == 'game_ready':
            data = msg['data']
            self.current_turn = (data['current_turn'] == self.username)
            self.opp = data['opponent']

            self.log_msg(f"Оба игрока установили секретные слова, щас начнем играть")

            self.tabs.setTabEnabled(1, True)
            self.tabs.setCurrentIndex(1)

            if self.current_turn:
                self.info_label.setText("Щас твой ход, ходи!!!")
                self.guess_btn.setEnabled(True)
            else:
                self.info_label.setText("Щас ходит твой противник!!!")
                self.guess_btn.setEnabled(False)

        
        elif msg_type == 'game_start':
            data = msg['data']
            self.game_started = True
            self.current_turn = (data['current_turn'] == self.username)
            self.opp = data['opponent']

            self.log_msg(f"Игра началась, твой противник {self.opp}")

            self.tabs.setTabEnabled(1, True)
            self.tabs.setCurrentIndex(1)

            if self.current_turn:
                self.info_label.setText("Щас твой ход, ходи!!!")
                self.guess_btn.setEnabled(True)
            else:
                self.info_label.setText("Щас ходит твой противник!!!")
                self.guess_btn.setEnabled(False)
        
        elif msg_type == 'guess_result':
            data = msg['data']
            word = data['word']
            feedback = data['feedback']
            game_state = data['game_state']

            self.guesses.append((word, feedback))
            self.current_turn = (game_state['current_turn'] == self.username)

            attempts_left = game_state.get('remaining_attempts', 6 - len(self.guesses))
            
            self.log_msg(f"Ваш ход: {word}, осталось попыток: {attempts_left}")

            if self.current_turn:
                self.info_label.setText("Щас твой ход, ходи!!!")
                self.guess_btn.setEnabled(True)
            else:
                self.info_label.setText("Щас ходит твой противник!!!")
                self.guess_btn.setEnabled(False)
            
            self.update_board()
        
        elif msg_type == 'opponent_move':
            game_state = msg['data']
            self.current_turn = (game_state['current_turn'] == self.username)

            self.log_msg(f"Противник сделал ход, всего сделал: {game_state['opp_guesses_count']}")

            if self.current_turn:
                attempts_left = game_state.get('remaining_attempts', 6 - len(self.guesses))
                self.info_label.setText("Щас твой ход, ходи!!!")
                self.guess_btn.setEnabled(True)
            else:
                self.info_label.setText("Щас ходит твой противник!!!")
                self.guess_btn.setEnabled(False)
        
        elif msg_type == 'game_over':
            data = msg['data']
            winner = data['winner']
            secret_word = data['secret_word']

            self.game_started = False
            self.guess_btn.setEnabled(False)   

            if winner == self.username:
                self.log_msg(f"Красавчик жи ес, ты выиграл, слово было: {secret_word}")
                self.info_label.setText("ТЫ ПОБЕДИЛ ДА НУ!!!!")     
            else:
                self.log_msg(f"Ты проиграл, слово было: {secret_word}")
                self.info_label.setText("ТЫ ПРОИГРАЛ!!!!")

        elif msg_type == 'error':
            QMessageBox.warning(self, "Ошибка", msg['data'])       

    def update_rooms_list(self, rooms_data):
        self.rooms_list.clear()

        for room in rooms_data:
            if room['status'] == 'waiting':
                status_icon = "🟢"
            elif room['status'] == 'playing':
                status_icon = "🟡"
            else:
                status_icon = "🔴"
            
            item_text = f"{status_icon} {room['room_name']} ({room['player_count']}/{room['max_players']})"

            item = QListWidgetItem(item_text)
            item.setData(Qt.ItemDataRole.UserRole, room['room_id'])

            self.rooms_list.addItem(item)
        
        self.update_room_info()
    
    def update_room_info(self):
        current_item = self.rooms_list.currentItem()
        
        if current_item:
            self.join_btn.setEnabled(True)
        else:
            self.join_btn.setEnabled(False)
        
        if self.room_id is not None:
            self.leave_btn.setEnabled(True)
        else:
            self.leave_btn.setEnabled(False)
    
    def handle_conn_lost(self):
        self.log_msg("Соединение с сервером потеряно")
        self.info_label.setText("Соединение потеряно")
        self.conn_btn.setEnabled(True)
        self.username_input.setEnabled(True)
        self.update_btn.setEnabled(False)
        self.join_btn.setEnabled(False)
        self.leave_btn.setEnabled(False)
        self.guess_btn.setEnabled(False)
        self.set_secret_word_btn.setEnabled(False)
        self.tabs.setTabEnabled(1, False)
        self.room_id = None
        self.opp = None
        self.game_started = False
    
    def update_board(self):
        for i in reversed(range(self.board_layout.count())):
            widget = self.board_layout.itemAt(i).widget()
            if widget:
                widget.setParent(None)

        max_attempts = 6
        for row in range(max_attempts):
            for col in range(self.word_length):
                box = QLabel()
                box.setFixedSize(50,50)
                box.setAlignment(Qt.AlignmentFlag.AlignCenter)
                box.setFrameStyle(QFrame.Shape.Box)
                box.setStyleSheet("font-weight: bold; font-size: 16px")

                if row < len(self.guesses):
                    word, feedback = self.guesses[row]
                    if col < len(word):
                        box.setText(word[col])
                        if col < len(feedback):
                            color = feedback[col]
                        else:
                            color = 'gray'
                        
                        if color == 'green':
                            box.setStyleSheet("background-color: #008000; color: white; font-weight: bold; font-size: 16px;")
                        elif color == 'yellow':
                            box.setStyleSheet("background-color: #ffff00; color: black; font-weight: bold; font-size: 16px;")
                        else:
                            box.setStyleSheet("background-color: #bbbbbb; color: white; font-weight: bold; font-size: 16px;")
                else:
                    box.setStyleSheet("background-color: #ffffff; color: black; font-weight: bold; font-size: 16px;")
                
                self.board_layout.addWidget(box, row, col)
    
    def log_msg(self, msg):
        self.log_text.append(f"{msg}")
    
    def closeEvent(self, event):
        if self.thread1:
            self.thread1.disconnect()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Wordle()
    window.show()

    sys.exit(app.exec())

