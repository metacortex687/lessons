from lxml.etree import CDATA, QName, SubElement
from spyne import AnyXml, Application, ServiceBase, Unicode, srpc
from spyne.const.xml import XSD
from spyne.interface import InterfaceDocumentsBase, Wsdl11
from spyne.model.complex import ComplexModel
from spyne.protocol.soap import Soap11
from spyne.server.wsgi import WsgiApplication

CORE = "http://v8.1c.ru/8.1/data/core"
VERSION_NS = "http://www.1c.ru/SaaS/1.0/WS"
EXCHANGE_NS = "http://www.1c.ru/SSL/Exchange_3_0_1_1"
INTERFACE_VERSION_PATH = "/ws/InterfaceVersion"
EXCHANGE_PATH = "/ws/Exchange_3_0_1_1"
INTERFACE_VERSION_PORT = "InterfaceVersionSoap"
EXCHANGE_PORT = "Exchange_3_0_1_1Soap"


class Array(ComplexModel):
    """Массив XDTO платформы 1С с элементами произвольного типа."""

    __namespace__ = CORE
    Value = AnyXml(max_occurs="unbounded")


class XDTOSoap11(Soap11):
    """Передаёт строковые элементы массива 1С с типом xs:string в SOAP-ответе.

    В WSDL поле Array.Value имеет тип xs:anyType. В ответе GetVersions строка
    версии записывается как текст элемента Value с атрибутом xsi:type="xs:string".
    """

    def get_polymorphic_target(self, cls, value):
        """Указывает строковый XML-тип для значения str в поле Array.Value."""
        if cls is Array.Value and isinstance(value, str):
            return Unicode, True
        return super().get_polymorphic_target(cls, value)


class OneCWsdl(Wsdl11):
    """Публикует сигнатуры SOAP-операций в формате, который понимает WSПрокси 1С."""

    @classmethod
    def documents(cls, interface):
        """Предоставляет Spyne WSDL для указанного сервиса 1С."""
        return InterfaceDocumentsBase(interface, wsdl11=cls(interface))

    def add_complex_type(self, cls, node):
        """Объявляет пустую последовательность для запроса без аргументов."""
        name = QName(cls.get_namespace(), cls.get_type_name()).text
        if len(node) == 0 and name in self.interface.service_method_map:
            SubElement(node, XSD("sequence"))
        super().add_complex_type(cls, node)


class InterfaceVersion(ServiceBase):
    """Сообщает мастеру 1С, какую версию интерфейса обмена вызвать."""

    __port_types__ = (INTERFACE_VERSION_PORT,)

    @srpc(
        _port_type=INTERFACE_VERSION_PORT,
        _returns=Unicode(min_occurs=1, nillable=False),
        _out_variable_name="return",
    )
    def GetVersion():
        """Возвращает версию сервиса обнаружения."""
        return "1.0"

    @srpc(
        Unicode(min_occurs=1, nillable=False),
        _port_type=INTERFACE_VERSION_PORT,
        _returns=Array.customize(min_occurs=1, nillable=False),
        _out_variable_name="return",
    )
    def GetVersions(InterfaceName):
        """Возвращает доступные версии запрошенного интерфейса."""
        return Array(Value=["3.0.1.1"] if InterfaceName == "ОбменДанными" else [])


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


interface_app = Application(
    [InterfaceVersion],
    VERSION_NS,
    name=InterfaceVersion.get_service_name(),
    documents_container=OneCWsdl.documents,
    in_protocol=Soap11(validator="schema"),
    # Сохраняем объявление xs для атрибута xsi:type="xs:string" в ответе GetVersions.
    out_protocol=XDTOSoap11(cleanup_namespaces=False),
)

exchange_app = Application(
    [Exchange_3_0_1_1],
    EXCHANGE_NS,
    name=Exchange_3_0_1_1.get_service_name(),
    documents_container=OneCWsdl.documents,
    in_protocol=Soap11(validator="schema"),
    out_protocol=Soap11(),
)


_services = {
    INTERFACE_VERSION_PATH: WsgiApplication(interface_app),
    EXCHANGE_PATH: WsgiApplication(exchange_app),
}

_path_aliases = {
    "/": INTERFACE_VERSION_PATH,
    "/ws/exchange_3_0_1_1.1cws": EXCHANGE_PATH,
}


def wsgi_app(environ, start_response):
    """Публикует отдельный WSDL и принимает SOAP-вызовы по адресу каждого сервиса."""

    # В WSDL по любому из адресов публикуем точку подключения мастера 1С.
    canonical_path = _path_aliases.get(environ["PATH_INFO"])
    if canonical_path is not None:
        environ = dict(environ, PATH_INFO=canonical_path)
    service = _services.get(environ["PATH_INFO"])

    if service is None:
        start_response("404 Not Found", [])
        return []
    return service(environ, start_response)
