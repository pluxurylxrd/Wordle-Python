import socket
import threading
import pickle
import random
from enum import Enum

class RoomStatus(Enum):
    WAITING = "waiting"
    PLAYING = "playing"
    FINISHED = "finished"

class Wordle:
    def __init__(self, player1, player2):
        self.players = {player1: None, player2: None}
        self.guess_words = {player1: [], player2: []}
        self.current_turn = random.choice([player1, player2])
        self.winner = None
        self.game_over = False
        self.max_attempts = 6
    
    def set_secret_word(self, player, word):
        self.players[player] = word.upper()
    
    def get_opponent(self, player):
        for username in self.players:
            if username != player:
                return username

    def make_guess(self, player, word):
        if player != self.current_turn or self.game_over:
            return None
        
        word = word.upper()

        if not isinstance(word, str) or len(word) != 5 or not word.isalpha():
            return {'type': 'error', 'data': 'Слово должно состоять ровно из 5 букв'}

        secret_word = self.players[self.get_opponent(player)]
        
        if secret_word is None:
            return None

        feedback = []
        for i, letter in enumerate(word):
            if i < len(secret_word) and letter == secret_word[i]:
                feedback.append('green')
            elif letter in secret_word:
                feedback.append('yellow')
            else:
                feedback.append('gray')
        
        self.guess_words[player].append((word, feedback))

        if word == secret_word:
            self.game_over = True
            self.winner = player
        elif len(self.guess_words[player]) >= self.max_attempts:
            self.game_over = True
            self.winner = self.get_opponent(player)
        else:
            self.current_turn = self.get_opponent(player)
        
        return feedback

    def get_game_state(self, player):
        opp = self.get_opponent(player)
        return {
            'my_guesses': self.guess_words[player],
            'opp_guesses_count': len(self.guess_words[opp]),
            'current_turn': self.current_turn,
            'game_over': self.game_over,
            'winner': self.winner,
            'opp_word_length': len(self.players[opp]) if self.players[opp] else 0,
            'remaining_attempts': self.max_attempts - len(self.guess_words[player])
        }

class Room:
    def __init__(self, room_id, room_name, max_players=2):
        self.room_id = room_id
        self.room_name = room_name
        self.max_players = max_players
        self.players = []
        self.game = None
        self.status = RoomStatus.WAITING
    
    def start_game(self):
        if len(self.players) == self.max_players:
            self.game = Wordle(self.players[0], self.players[1])
            self.status = RoomStatus.PLAYING
    
    def add_player(self, username):
        if len(self.players) < self.max_players and username not in self.players:
            self.players.append(username)
            
            if len(self.players) == self.max_players:
                self.start_game()
            return True
        
        return False
    
    def remove_player(self, username):
        if username in self.players:
            self.players.remove(username)

            if len(self.players) == 0:
                return True
            
            if self.status == RoomStatus.PLAYING and self.game:
                self.game.game_over = True
                self.status = RoomStatus.FINISHED
        return False
    
    def get_room_info(self):
        return {
            'room_id': self.room_id,
            'room_name': self.room_name,
            'players': self.players.copy(),
            'player_count': len(self.players),
            'max_players': self.max_players,
            'status': self.status.value
        }

class Server:
    def __init__(self, host='127.0.0.1', port=12345):
        self.host = host
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.rooms = {}
        self.players = {}
        self.create_default_rooms()

    def create_default_rooms(self):
        default_rooms = ["Комната 1", "Комната 2", "Комната 3", "Комната 4", "Комната 5"]
        
        for i, room_name in enumerate(default_rooms,1):
            self.rooms[i] = Room(i, room_name)
    
    def handle_client(self, client_sock):
        username = None

        try:
            while True:
                data = client_sock.recv(4096)
                if not data:
                    break
                
                msg = pickle.loads(data)

                response = self.proccess_msg(msg, client_sock)
                if response:
                    client_sock.send(pickle.dumps(response))
        except (ConnectionAbortedError, ConnectionResetError):
            print(f"Клиент {username} отключился")
        except Exception as e:
            print(f"Ошибка у клиента {username} - {e}")
        finally:
            if client_sock in self.players:
                player_data = self.players[client_sock]
                username = player_data['username']
                room_id = player_data['room_id']

                if room_id and room_id in self.rooms:
                    room = self.rooms[room_id]
                    remove = room.remove_player(username)

                    for player in room.players:
                        if player != username:
                            for sock, data in self.players.items():
                                if data.get('username') == player:
                                    try:
                                        sock.send(pickle.dumps({
                                            'type': 'player_left',
                                            'data': {
                                                'username': username,
                                                'room_info': room.get_room_info()
                                            }
                                        }))
                                    except:
                                        pass
                    if remove:
                        room.players = []
                        room.game = None
                        room.status = RoomStatus.WAITING
                        print(f"Комната {room_id} перезапущена")
                try:
                    del self.players[client_sock]
                except KeyError:
                    pass
            
            try:
                client_sock.close()
            except:
                pass

    def proccess_msg(self, msg, client_sock):
        msg_type = msg.get('type')

        if msg_type == 'signup':
            username = msg['data']

            if any(data.get('username') == username for data in self.players.values()):
                return {'type': 'error', 'data': 'Такое имя у пользователя уже есть'}
        
            self.players[client_sock] = {'username': username, 'room_id': None}
            return {'type': 'signup_success', 'data': username}
        
        elif msg_type== 'get_rooms':
            rooms_info = []
            for room in self.rooms.values():
                rooms_info.append(room.get_room_info())
            
            return {'type': 'rooms_list', 'data': rooms_info}
        
        elif msg_type == 'join_room':
            username = self.players[client_sock]['username']
            room_id = msg['data']

            if room_id not in self.rooms:
                return {'type': 'error', 'data': 'Такой комнаты нет'}
            
            room = self.rooms[room_id]

            if username in room.players:
                return {'type': 'error', 'data': 'Вы уже в этой комнате'}
            
            if len(room.players) >= room.max_players:
                return {'type': 'error', 'data': 'Комната переполнена'}
            
            success = room.add_player(username)
            if not success:
                return {'type': 'error', 'data': 'Ошибка подключения к комнате'}
            
            self.players[client_sock]['room_id'] = room_id
            print(f"{username} подключился к комнате {room.room_name}")

            room_info = room.get_room_info()

            for player in room.players:
                for sock, data in self.players.items():
                    if data.get('username') == player:
                        try:
                            sock.send(pickle.dumps({
                                'type': 'room_updated',
                                'data': room_info
                            }))
                        except Exception as e:
                            print(f'Ошибка при уведомлении игроков {e}')
            
            if room.status == RoomStatus.PLAYING and room.game:
                print(f"В комнате {room_id} ща игра начнется")
                for player in room.players:
                    for sock, data in self.players.items():
                        if data.get('username') == player:
                            try:
                                sock.send(pickle.dumps({
                                    'type': 'game_start',
                                    'data': {
                                        'current_turn': room.game.current_turn,
                                        'word_length': 5,
                                        'opponent': room.game.get_opponent(player)
                                    }
                                }))
                            except Exception as e:
                                print(f'Ошибка при уведомлении игроков {e}')

            self.broadcast_rooms_list()

            return {
                'type': 'room_joined',
                'data': room_info
            }

        elif msg_type == 'leave_room':
            username = self.players[client_sock]['username']
            room_id = self.players[client_sock].get('room_id')

            if room_id and room_id in self.rooms:
                room = self.rooms[room_id]
                remove = room.remove_player(username)
                self.players[client_sock]['room_id'] = None
                print(f"{username} ливнул из комнаты {room.room_name}")

                for player in room.players:
                    for sock, data in self.players.items():
                        if data.get('username') == player:
                            try:
                                sock.send(pickle.dumps({
                                    'type': 'player_left',
                                    'data': {
                                        'username': username,
                                        'room_info': room.get_room_info()
                                    }
                                }))
                            except Exception as e:
                                print(f'Ошибка при уведомлении игроков {e}')
                
                if remove:
                    room.players = []
                    room.game = None
                    room.status = RoomStatus.WAITING
                    print(f"комната {room_id} перезапущена")
                
                self.broadcast_rooms_list()

                return {'type': 'room_left', 'data': 'Вы покинули комнату'}
            
            return {'type': 'error', 'data': 'Вы не в комнате'}
        
        elif msg_type == 'set_secret_word':
            username = self.players[client_sock]['username']
            room_id = self.players[client_sock]['room_id']
            word = msg['data']

            if not isinstance(word, str) or len(word) != 5 or not word.isalpha():
                return {'type': 'error', 'data': 'Секретное слово должно состоять ровно из 5 букв'}

            if room_id not in self.rooms or not room_id:
                return {'type': 'error', 'data': 'вы не находитесь в комнате'}
            room = self.rooms[room_id]

            if room.status != RoomStatus.PLAYING or not room.game:
                return {'type': 'error', 'data': 'Игра еще не началась'}
            
            room.game.set_secret_word(username, word)
            print(f"{username} придумал секретное слово")

            if all(word is not None for word in room.game.players.values()):
                print(f'{room_id}: оба игрока придумали секрет слово')
                for player in room.players:
                    for sock, data in self.players.items():
                        if data.get('username') == player:
                            try:
                                sock.send(pickle.dumps({
                                    'type': 'game_ready',
                                    'data': {
                                        'current_turn': room.game.current_turn,
                                        'opponent': room.game.get_opponent(player)
                                    }
                                }))
                            except Exception as e:
                                print(f'Ошибка {e}')
            
            return {'type': 'secret_word_was_set', 'data': 'Секретное слово установили'}
        
        elif msg_type == 'make_guess':
            username = self.players[client_sock]['username']
            room_id = self.players[client_sock]['room_id']
            word = msg['data']
            if room_id not in self.rooms or not room_id:
                return {'type': 'error', 'data': 'вы не находитесь в комнате'}
            room = self.rooms[room_id]

            if room.status != RoomStatus.PLAYING or not room.game:
                return {'type': 'error', 'data': 'Игра еще не началась'}
            
            if None in room.game.players.values():
                return {'type': 'error', 'data': 'Оба игрока должны установить секретное слово'}
            
            feedback = room.game.make_guess(username, word)

            if feedback is None:
                return {'type': 'error', 'data': 'Не ваш ход или секретное слово не установлен'}
            
            response = {
                'type': 'guess_result',
                'data': {
                    'word': word,
                    'feedback': feedback,
                    'game_state': room.game.get_game_state(username)
                }
            }

            opp = room.game.get_opponent(username)
            for sock, data in self.players.items():
                if data.get('username') == opp:
                    try:
                        sock.send(pickle.dumps({
                            'type': 'opponent_move',
                            'data': room.game.get_game_state(opp)
                        }))
                    except Exception as e:
                        print(f"Ошибка уведомления {e}")
            
            if room.game.game_over:
                room.status = RoomStatus.FINISHED
                print(f"В комнате {room_id} завершилась игра, победитель: {room.game.winner}")

                for player in room.players:
                    opponent = room.game.get_opponent(player)
                    secret_for_player = room.game.players[opponent]
                    for sock, data in self.players.items():
                        if data.get('username') == player:
                            try:
                                sock.send(pickle.dumps({
                                    'type': 'game_over',
                                    'data': {
                                        'winner': room.game.winner,
                                        'secret_word': secret_for_player
                                    }
                                }))
                            except Exception as e:
                                print(f"Ошибка уведомления {e}")
                
                self.broadcast_rooms_list()
            
            return response
        
        else:
            return {'type': 'error', 'data': 'Неверный msg_type'}


    def start(self):
        try:
            self.sock.bind((self.host, self.port))
            self.sock.listen(10)

            print(f"Сервер запущен, {self.host}:{self.port}")

            while True:
                client_sock, addr = self.sock.accept()
                print(f"Подключился клиент {addr}")

                client_thread = threading.Thread(target=self.handle_client, args=(client_sock,), daemon=True)
                client_thread.start()
        except Exception as e:
            print(f"Ошибка при запуске сервера {e}")
    
    def broadcast_rooms_list(self):
        rooms_info = []
        for room in self.rooms.values():
            rooms_info.append(room.get_room_info())
        
        for client_sock in list(self.players.keys()):
            try:
                client_sock.send(pickle.dumps({
                    'type': 'rooms_list',
                    'data': rooms_info
                }))
            except:
                if client_sock in self.players:
                    try:
                        del self.players[client_sock]
                    except:
                        pass

if __name__ == '__main__':
    server = Server()
    server.start()
