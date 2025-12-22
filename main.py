from kivy.app import App
from kivy.uix.widget import Widget
from kivy.clock import Clock

class GameWidget(Widget):
    def update(self, dt):
        pass

class MyGame(App):
    def build(self):
        game = GameWidget()
        Clock.schedule_interval(game.update, 1.0 / 60.0)
        return game

if __name__ == "__main__":
    MyGame().run()
