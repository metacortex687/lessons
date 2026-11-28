**Наследование реализации.**

```python
class Array:
	...
	
class Stack(Array):
	def push(self, item):
		if self.size() >= self.capacity():
			self.recize(self.capacity()*2)
			self[self.size()] = item
			
		
	
```


**Льготное наследование.**

В первую очередь приходят в голову классы из фреймворков.

Например, базовый класс сервиса в `spyne`, в котором есть константы, которые можно переопределять при наследовании. Могу добавлять свои команды, используя аннотации типов, которые станут доступны как команды веб-сервиса.

```python
class Exchange_3_0_1_1(ServiceBase):
    """Обслуживает обращения 1С к интерфейсу обмена версии 3.0.1.1."""

    __port_types__ = (EXCHANGE_PORT,)

    @srpc(
        _port_type=EXCHANGE_PORT,
        _returns=Unicode(min_occurs=1, nillable=True),
        _out_variable_name="return",
    )
    def Ping():
        """Подтверждает доступность сервиса обмена пустой строкой."""
        # Пустую CDATA Zeep читает как "", а элемент без текста — как None.
        return CDATA("")
```