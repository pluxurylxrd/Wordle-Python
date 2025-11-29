import socket
import pickle
import threading
from PyQt6.QtCore import QObject, pyqtSignal

class Client(QObject):
    msg_received = pyqtSignal(dict)
    conn_lost = pyqtSignal()

    def __init__(self, host = '127.0.0.1', port=12345):
        super().__init__()
        self.host = host
        self.port = port
        self.sock = None
        self.running = False
        self.thread1 = None

    def get_msgs(self):
        while self.running:
            try:
                data = self.sock.recv(4096)
                if not data:
                    break

                try:
                    msg = pickle.loads(data)
                except Exception as e:
                    print(f"Ошибка при разборе сообщения: {e}")
                    continue

                self.msg_received.emit(msg)

            except Exception as e:
                print(f"Ошибка получения сообщений {e}")
                break
        
        self.running = False
        try:
            self.sock.close()
        except:
            pass
        self.conn_lost.emit()
    
    def send_msg(self, msg_type, data = None):
        if self.sock:
            try:
                msg = {'type': msg_type, 'data': data}
                self.sock.sendall(pickle.dumps(msg))
            except Exception as e:
                print(f"Ошибка отправки сообщения {e}")
    
    def connect_to_serv(self, username):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((self.host, self.port))

            signup_msg = {'type': 'signup', 'data': username}
            self.sock.sendall(pickle.dumps(signup_msg))

            response_data = self.sock.recv(4096)
            response = pickle.loads(response_data)

            if response.get('type') == 'signup_success':
                self.running = True
                self.thread1 = threading.Thread(target=self.get_msgs, daemon=True)
                self.thread1.start()
                return True, "Подключение успешно"
            else:
                try:
                    self.sock.close()
                except:
                    pass
                self.sock = None
                return False, response.get('data', 'Ошибка подключения')
            
        except Exception as e:
            try:
                if self.sock:
                    self.sock.close()
            except:
                pass
            self.sock = None
            return False, f"Ошибка подключения: {str(e)}"

    def disconnect(self):
        self.running = False  
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except:
                pass
            try:
                self.sock.close()
            except:
                pass
            self.sock = None
