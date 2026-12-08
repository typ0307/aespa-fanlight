#!/usr/bin/env python3
"""Interactive BLE RGB sample for aespa OFL01/OFL02."""

import argparse
import asyncio
import math
import sys

from bleak import BleakClient, BleakScanner

SERVICE_UUID = "00010203-0405-0607-0809-0a0b0c0d1911"
REPLY_UUID = "00010203-0405-0607-0809-0a0b0c0d2b19"
DEVICE_NAMES = ("SME-aespa-OFL01", "aespa_OFL_V2")


def parse_rgb(value: str) -> tuple[int, int, int]:
    text = value.strip().removeprefix("#")
    if len(text) != 6:
        raise argparse.ArgumentTypeError("RGB 색상은 RRGGBB 또는 #RRGGBB 형식입니다.")
    try:
        return tuple(bytes.fromhex(text))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"잘못된 RGB 색상: {value}") from exc


def make_packet(rgb: tuple[int, int, int]) -> bytes:
    """Build the confirmed 11-byte Reply RGB frame."""
    r, g, b = rgb
    frame = bytes((0x01, 0x01, 0x0B, 0x00, 0x00, r, g, b, 0x00, 0x00))
    checksum = sum(frame[2:10]) & 0xFF
    return frame + bytes((checksum,))


def is_target_name(name: str) -> bool:
    normalized = name.casefold()
    return "aespa" in normalized and "ofl" in normalized


async def choose_device(scan_seconds: float):
    print(f"aespa 응원봉 검색 중 ({scan_seconds:g}초)…")
    found = await BleakScanner.discover(timeout=scan_seconds, return_adv=True)
    matches = []
    for device, adv in found.values():
        name = adv.local_name or device.name or ""
        if is_target_name(name):
            matches.append((device, name, adv.rssi))

    if not matches:
        raise RuntimeError(
            "aespa 응원봉을 찾지 못했습니다. 응원봉 전원을 확인하고 "
            "SMTOWN/LightBlue 연결을 해제한 뒤 다시 실행하세요."
        )

    print("\n검색된 응원봉:")
    for index, (_, name, rssi) in enumerate(matches, start=1):
        print(f"{index}. {name} (RSSI {rssi} dBm)")

    while True:
        answer = await asyncio.to_thread(input, "사용할 응원봉 번호: ")
        try:
            selected = int(answer.strip()) - 1
            if 0 <= selected < len(matches):
                return matches[selected][0], matches[selected][1]
        except ValueError:
            pass
        print(f"1부터 {len(matches)} 사이의 번호를 입력하세요.")


async def send_one_color(device, name: str, rgb: tuple[int, int, int]):
    async with BleakClient(device) as client:
        services = client.services
        if services.get_service(SERVICE_UUID) is None:
            raise RuntimeError("Fanlight BLE 서비스를 찾지 못했습니다.")
        reply = services.get_characteristic(REPLY_UUID)
        if reply is None or "write-without-response" not in reply.properties:
            raise RuntimeError("쓰기 가능한 Reply 특성을 찾지 못했습니다.")

        await client.write_gatt_char(REPLY_UUID, make_packet(rgb), response=False)
        print(f"{name}에 #{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X} 전송 완료")


async def play_palette(device, name: str, colors, interval_ms: int, transition_seconds: float, loops: int):
    interval = interval_ms / 1000
    steps = max(1, math.ceil(transition_seconds / interval))
    async with BleakClient(device) as client:
        services = client.services
        if services.get_service(SERVICE_UUID) is None:
            raise RuntimeError("Fanlight BLE 서비스를 찾지 못했습니다.")
        reply = services.get_characteristic(REPLY_UUID)
        if reply is None or "write-without-response" not in reply.properties:
            raise RuntimeError("쓰기 가능한 Reply 특성을 찾지 못했습니다.")

        print(f"{name} 연결됨. Ctrl+C로 중지합니다.")
        current = colors[0]
        await client.write_gatt_char(REPLY_UUID, make_packet(current), response=False)
        cycle = 0
        while loops == 0 or cycle < loops:
            for target in colors[1:] + [colors[0]]:
                start = current
                for step in range(1, steps + 1):
                    current = tuple(
                        round(a + (b - a) * step / steps)
                        for a, b in zip(start, target)
                    )
                    await client.write_gatt_char(REPLY_UUID, make_packet(current), response=False)
                    await asyncio.sleep(interval)
            cycle += 1
            print(f"팔레트 반복 {cycle}")


def parse_args():
    parser = argparse.ArgumentParser(description="aespa OFL01/OFL02 BLE RGB 샘플")
    parser.add_argument("--scan-seconds", type=float, default=15, help="BLE 검색 시간")
    parser.add_argument("--color", type=parse_rgb, help="한 번 보낼 색상, 예: FF0000")
    parser.add_argument("--palette", help="페이드 팔레트, 예: FF0000,00FF00,0000FF")
    parser.add_argument("--interval-ms", type=int, default=400, help="팔레트 전송 간격(ms)")
    parser.add_argument("--transition-seconds", type=float, default=3.0, help="색 사이 전환 시간")
    parser.add_argument("--loops", type=int, default=0, help="반복 횟수; 0은 Ctrl+C까지 반복")
    args = parser.parse_args()
    if args.scan_seconds <= 0 or args.interval_ms < 100:
        parser.error("검색 시간은 양수, 전송 간격은 100ms 이상이어야 합니다.")
    if args.transition_seconds <= 0 or args.loops < 0:
        parser.error("전환 시간은 양수이고 반복 횟수는 0 이상이어야 합니다.")
    if args.palette and args.color:
        parser.error("--color와 --palette는 함께 사용할 수 없습니다.")
    if args.palette:
        try:
            args.colors = [parse_rgb(value) for value in args.palette.split(",") if value.strip()]
        except argparse.ArgumentTypeError as exc:
            parser.error(str(exc))
        if len(args.colors) < 2:
            parser.error("--palette에는 색상을 두 개 이상 지정하세요.")
    return args


async def main(args):
    device, name = await choose_device(args.scan_seconds)
    if args.palette:
        await play_palette(device, name, args.colors, args.interval_ms, args.transition_seconds, args.loops)
    else:
        await send_one_color(device, name, args.color or (255, 0, 0))


if __name__ == "__main__":
    try:
        asyncio.run(main(parse_args()))
    except KeyboardInterrupt:
        print("\n중지됨")
    except Exception as exc:
        print(f"오류: {exc}", file=sys.stderr)
        raise SystemExit(1)
