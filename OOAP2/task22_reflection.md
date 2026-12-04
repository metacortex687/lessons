Для наследования двух иерархий пришел к варианту похожему как в решении.

У меня:

```python
class Character:
    def __init__(self, charaster_class: CharacterClassBase, race: RaceBase):
        self._charaster_class = charaster_class
        self._race = race
        
    def max_mana(self):
        return self._race.base_mana()*self._charaster_class.mana_multiplier()
```

В решении урока:
```python
class Hero():
    def __init__(self, race, game_class):
        self.race = race
        self.game_class = game_class
```

Это кажется удобным, когда нужна возможность комбинаторного разнообразия.

В случае если надо ограничить разнообразие типов, тогда можно выбрать одну иерархию как основную, вторую передавать как параметр в конструктор. Или если есть множественное наследование и надо ограничить число вариантов, то сразу наследовать от двух иерархий. В этом случае доступные варианты будут заданы статически.