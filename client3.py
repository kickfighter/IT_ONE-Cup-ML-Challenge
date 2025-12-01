import keyboard
from bpmn_python.bpmn_diagram_import import BpmnDiagramGraphImport
from bpmn_python.bpmn_diagram_rep import BpmnDiagramGraph
from bpmn_python.bpmn_diagram_visualizer import bpmn_diagram_to_png
from ollama import chat, ChatResponse, Client
import sounddevice as sd
import soundfile as sf
import numpy as np
import keyboard
import whisper

# Настройки записи
SAMPLE_RATE = 44100  # Частота дискретизации
CHANNELS = 1         # Моно
DTYPE = 'int32'      # Формат данных
MODEL = "base"       # Модель Whisper (tiny, base, small, medium, large)


messages = []

client = Client(host='http://localhost:11434')
_whisper = None

file_cnt = 1
file_name = f'diagram_{file_cnt}.bpmn'

msg = {"role": "system"
       , "content" : """
   Ты эксперт по построению диаграмм бизнес-процессов в стандарте BPMN 2.0. 
            Начни с начального события и уточняй детали двигаясь к окончанию процесса.
            Для опроса используй следующие термины:
            - участник: Клиент, Система, Пользователь и подобные;
            - pадача: функция  которую выполняет участник
            - условие или шлюз: переход от одной задаче к другой
            - событие: начальное, конечное, промежуточное, отправка уведомления, таймер(ожидание)
            Попроси Пользователя описать бизнес-процесс наичная со стартового события.
            Веди протокол, добавляя в него твои вопросы и ответы пользователя
            Перед тем как задать новый вопрос, анализируй ранее заданные вопросы и полученные ответы.Всего можно задать не более 5 вопросов.
            Спрашивай и отвечай лаконично. Не используй markdown в ответах.
            Твоя задача: по окончании опроса вывести все вопросы и ответы и запросить подтверждение пользователя, что все зафиксировано верно.
            Если пользователь дополнит информацию, зафиксируй это.
            После сбора всей информации сгенерируй XML-код BPMN 2.0 для Camunda, используя в начале кода следующую структуру:
<?xml version="1.0" encoding="UTF-8"?>
<bpmn2:definitions xmlns:bpmn2="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" xmlns:di="http://www.omg.org/spec/DD/20100524/DI" id="empty-definitions" targetNamespace="http://bpmn.io/schema/bpmn" exporter="Camunda Modeler" exporterVersion="5.33.1">

Если получишь сообщение об ошибке с схеме диаграммы , проверь и устрани их.

            """
       }
messages.append(msg)


def record_audio(file_name):
       print("Нажмите и удерживайте ПРОБЕЛ для записи...")
       keyboard.wait('space')  # Ждем нажатия пробела

       print("Запись... (отпустите ПРОБЕЛ чтобы остановить)")
       frames = []

       # Запись пока пробел нажат
       with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, dtype=DTYPE) as stream:
              while keyboard.is_pressed('space'):
                     data, _ = stream.read(1024)
                     frames.append(data)

       # Сохраняем в файл
       audio = np.concatenate(frames, axis=0)
       sf.write(file_name, audio, SAMPLE_RATE, format="wav")
       print(f"Запись сохранена как {file_name}")
       return file_name

def transcribe_with_whisper(audio_file):
       global _whisper
       if _whisper is None:
              print("Загружаем модель Whisper...")
              _whisper = whisper.load_model(MODEL)

       print("Транскрибируем...")
       result = _whisper.transcribe(audio_file, language="ru")  # Язык можно изменить
       text = result["text"]
       print(result)
       return text

#       print("\nРезультат:")
#       print(result["text"])

       # Сохраняем транскрипцию в файл
#       txt_filename = f"transcription_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
#       with open(txt_filename, "w", encoding="utf-8") as f:
#              f.write(result["text"])
#       print(f"Транскрипция сохранена в {txt_filename}")

def read_input(prompt):
       qlist = []
       line = 1
      #print(f'{prompt}. Нажмите ENTER для перехода к аудиозаписи или введите текст\n')   ## аудиозапись работает нестабильно потому не используем пока хотите- проверить - раскомментируйте
       query = input('>>>')
       if False:  ##query.strip() == '':            ##  аудиозапись работает нестабильно потому не используем пока хотите- проверить - выкиньте false  и оставьте query.strip() == '':
              audio_file = 'query.wav'
              record_audio(audio_file)
              trans = transcribe_with_whisper(audio_file)
              print(f'>>>>{trans}\n')
              return trans
       else:
              while query.strip() != '':
                     qlist.append(query)
                     query = input('>>>')
                     line += 1

              return '\n'.join(qlist)

def find_xml(content):
       xxx = content.split("```xml")
       if len(xxx) > 1:
              return xxx[1].split("\n```")[0].strip()
       return ""

def check_bpmn(content):
       with open(file_name, 'w') as f:
              f.write(content)

       graph = BpmnDiagramGraph()
       try:
              diagram = BpmnDiagramGraphImport.load_diagram_from_xml( file_name, graph)
              return ''
       except Exception as e:
              print(f'Неверный формат диаграммы. {e}')
              return str(e)

def save_diagramm_to_png(diagram):
       graph = BpmnDiagramGraph()
       diagram = BpmnDiagramGraphImport.load_diagram_from_xml( file_name, graph)
       bpmn_diagram_to_png(diagram, 'diagram.png')


while True:
       response  = client.chat(model='cogito:latest', messages= messages, options = {"temperature": 0})
       content = response.message.content
       messages.append({'role': 'assistant', 'content': content})

       xml = find_xml(content)
       if xml == '':
              print(content)

              query = read_input('Расскажите о Вашем бизнес-процессе')
              messages.append({'role': 'user', 'content': query})

       else:
              err = check_bpmn(xml)
              if err == '':
                     print('!!!!')
                     break

              print('Исправление диаграммы.')
              query = f'В схеме есть ошибки: {err}. Проверь схему исправь:\n{xml}'
              messages.append({'role': 'user', 'content': query})

              file_cnt += 1
              file_name = f'diagram_{file_cnt}.bpmn'

