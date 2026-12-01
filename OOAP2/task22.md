Наследование вида.
Вариант, когда один признак выбран первичным.
```python
from abc import ABC, abstractmethod

class RaceBase(ABC):
    def base_mana() -> float:
        raise NotImplementedError()

class Elf(RaceBase):
    def base_mana() -> float:
        return 200
        
class Troll(RaceBase):
    def base_mana() -> float:
        return 50
        
class Human(RaceBase):
    def base_mana() -> float:
        return 100


class CharacterBase(ABC):
    def __init__(self, race: RaceBase) -> None:
        self._race = race
    
    def max_mana() -> float:
        raise NotImplementedError()
        
        
class Warior(CharacterBase):
    def max_mana() -> float:
        return 0.25 * self._race.base_mana()
        
class Mage(CharacterBase):
    def max_mana() -> float:
        return 2.0 * self._race.base_mana()
        
class Palladin(CharacterBase):
    def max_mana() -> float:
        return 1.20 * self._race.base_mana()

```


---

Вариант иерархии через множественное наследование:

```python
from abc import ABC, abstractmethod

class RaceBase(ABC):
    def base_mana() -> float:
        raise NotImplementedError()

class Elf(RaceBase):
    def base_mana() -> float:
        return 200
        
class Troll(RaceBase):
    def base_mana() -> float:
        return 50
        
class Human(RaceBase):
    def base_mana() -> float:
        return 100


class CharacterClassBase(ABC):
    def mana_class_multiplier() -> float:
        raise NotImplementedError()
        
        
class Warior(CharacterClassBase):
    def mana_class_multiplier() -> float:
        return 0.25
        
class Mage(CharacterClassBase):
    def mana_class_multiplier() -> float:
        return 2.0
        
class Palladin(CharacterClassBase):
    def mana_class_multiplier() -> float:
        return 1.20



class WariorElf(Warior, Elf):
    def max_mana(self):
        return base_mana()*mana_class_multiplier()
        
```

Для этого случая множественно наследование кажется очень неудобным, в этом случае потребуется `3*3=9` статически заданных типов. 

Более удачным кажется вариант такой:

```python
class RaceBase(ABC):
    def base_mana() -> float:
        raise NotImplementedError()

class CharacterClassBase(ABC):
    def mana_class_multiplier() -> float:
        raise NotImplementedError()

...

class Character:
    def __init__(self, charaster_class: CharacterClassBase, race: RaceBase):
        self._charaster_class = charaster_class
        self._race = race
        
    def max_mana(self):
        return self._race.base_mana()*self._charaster_class.mana_multiplier()
        
```

