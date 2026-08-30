import argparse
import socket
from http import HTTPStatus
from urllib.parse import urlsplit, parse_qs


def receive_request(client_socket):
    request = bytearray()

    while b"\r\n\r\n" not in request:
        chunk = client_socket.recv(4096)

        if not chunk:
            break

        request.extend(chunk)

        if len(request) > 65536:
            raise ValueError("Request headers are too large")

    return bytes(request)


def get_response_status(target):
    query = urlsplit(target).query
    parameters = parse_qs(query, keep_blank_values=True)
    status_values = parameters.get("status")

    if not status_values:
        return HTTPStatus.OK

    try:
        status_code = int(status_values[0])
        return HTTPStatus(status_code)
    except (ValueError, TypeError):
        return HTTPStatus.OK


def handle_client(client_socket, client_address):
    request_data = receive_request(client_socket)

    if not request_data:
        return

    request_text = request_data.decode("iso-8859-1")
    header_section = request_text.split("\r\n\r\n", 1)[0]
    request_lines = header_section.split("\r\n")

    request_line = request_lines[0]
    request_line_parts = request_line.split()

    if len(request_line_parts) < 2:
        raise ValueError("Invalid HTTP request line")

    method = request_line_parts[0]
    target = request_line_parts[1]
    request_headers = request_lines[1:]

    status = get_response_status(target)
    status_text = f"{status.value} {status.phrase}"

    body_lines = [
        f"Request Method: {method}",
        f"Request Source: {client_address}",
        f"Response Status: {status_text}",
        *request_headers,
    ]

    body = "\r\n".join(body_lines).encode("utf-8")

    response_headers = [
        f"HTTP/1.1 {status_text}",
        "Content-Type: text/plain; charset=utf-8",
        f"Content-Length: {len(body)}",
        "Connection: close",
        "",
        "",
    ]

    response = "\r\n".join(response_headers).encode("ascii") + body
    client_socket.sendall(response)


def run_server(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_REUSEADDR,
            1,
        )
        server_socket.bind((host, port))
        server_socket.listen()

        print(f"Echo server started: http://{host}:{port}")

        while True:
            client_socket, client_address = server_socket.accept()

            with client_socket:
                try:
                    handle_client(client_socket, client_address)
                except (ConnectionError, ValueError, UnicodeError) as error:
                    print(f"Request processing error: {error}")


def main():
    parser = argparse.ArgumentParser(description="HTTP echo server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    arguments = parser.parse_args()

    try:
        run_server(arguments.host, arguments.port)
    except KeyboardInterrupt:
        print("\nServer stopped")


if __name__ == "__main__":
    main()