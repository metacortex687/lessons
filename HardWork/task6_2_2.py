from threading import Thread
from wsgiref.simple_server import make_server

import pytest
from zeep import Client
from zeep.transports import Transport

from soap import SoapHttpServer, wsgi_app


@pytest.fixture(scope="session")
def soap_server_url():
    """Запускает оба сервиса и предоставляет их общий базовый адрес."""
    with make_server("127.0.0.1", 0, wsgi_app, server_class=SoapHttpServer) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


@pytest.fixture(scope="session")
def interface_version_client(soap_server_url):
    """Загружает WSDL InterfaceVersion по адресу, который использует мастер 1С."""
    return wsdl_client(f"{soap_server_url}/ws/InterfaceVersion?wsdl")


@pytest.fixture(scope="session")
def exchange_3_0_1_1_client(soap_server_url):
    """Подключает клиент к WSDL сервиса Exchange_3_0_1_1."""
    return wsdl_client(f"{soap_server_url}/ws/Exchange_3_0_1_1?wsdl")


def wsdl_client(url):
    """Ограничивает ожидание WSDL и ответа SOAP пятью секундами."""
    return Client(url, transport=Transport(timeout=5, operation_timeout=5))