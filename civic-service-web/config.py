"""应用配置，可通过 FLASK_ 前缀的环境变量覆盖。"""


class Config:
    APP_NAME = "便民服务大厅"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    MAX_CONTENT_LENGTH = 256 * 1024

