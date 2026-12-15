"""模拟剪贴板分步写入：先放文件路径，150ms 后再补图片数据。"""
import sys
from PySide6.QtCore import QTimer, QUrl
from PySide6.QtCore import QMimeData
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtWidgets import QApplication

IMG = r"C:\Users\ZHONG\Pictures\LocalModel.jpg"

app = QApplication(sys.argv)
clip = QGuiApplication.clipboard()
print("剪贴板格式:", clip.mimeData().formats()[:4])

import os
import time

seed = int(time.time() * 1000) % 200
img = QImage(200 + seed, 150 + seed, QImage.Format_ARGB32)
img.fill(0xFF000000 | (seed << 16) | ((seed * 3 % 200) << 8) | 0x66)
os.makedirs(r"C:\Users\ZHONG\Pictures", exist_ok=True)
img.save(IMG, "JPG")


def step1():
    md = QMimeData()
    md.setUrls([QUrl.fromLocalFile(IMG)])
    clip.setMimeData(md)
    print("步骤1：只放文件路径", IMG)


def step2():
    md = QMimeData()
    md.setImageData(img)
    md.setUrls([QUrl.fromLocalFile(IMG)])
    clip.setMimeData(md)
    print("步骤2：补上图片数据")


QTimer.singleShot(50, step1)
QTimer.singleShot(200, step2)
QTimer.singleShot(900, app.quit)
app.exec()
print("完成")
