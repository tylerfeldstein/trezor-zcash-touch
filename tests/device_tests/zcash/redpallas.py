"""Verification of RedPallas spend authorization signatures, for tests only."""

from hashlib import blake2b

P = 0x40000000000000000000000000000000224698FC094CF91B992D30ED00000001
Q = 0x40000000000000000000000000000000224698FC0994A8DD8C46EB2100000001
# pallas::Point::hash_to_curve("z.cash:Orchard")(b"G"), see the reddsa crate
BASEPOINT = bytes.fromhex(
    "63c975b884721a8d0ca1707be30c7f0c5f445f3e7c188d3b06d6f128b32355b7"
)


def _sqrt(n: int) -> int:
    # Tonelli-Shanks, 5 is not a square
    s, q = 32, (P - 1) >> 32
    z, x, t = pow(5, q, P), pow(n, (q + 1) // 2, P), pow(n, q, P)
    while t != 1:
        i, u = 0, t
        while u != 1:
            u = u * u % P
            i += 1
            if i == s:
                raise ValueError("not a square")
        b = pow(z, 1 << (s - i - 1), P)
        s, z, x, t = i, b * b % P, x * b % P, t * b * b % P
    return x


def _decode(data: bytes):
    n = int.from_bytes(data, "little")
    x, sign = n & ((1 << 255) - 1), n >> 255
    assert 0 < x < P
    y = _sqrt((pow(x, 3, P) + 5) % P)
    return x, y if y & 1 == sign else P - y


def _add(a, b):
    if a is None or b is None:
        return a or b
    if a[0] == b[0]:
        if (a[1] + b[1]) % P == 0:
            return None
        m = 3 * a[0] * a[0] * pow(2 * a[1], -1, P)
    else:
        m = (b[1] - a[1]) * pow(b[0] - a[0], -1, P)
    x = (m * m - a[0] - b[0]) % P
    return x, (m * (a[0] - x) - a[1]) % P


def _mul(k: int, point):
    result = None
    while k:
        if k & 1:
            result = _add(result, point)
        point = _add(point, point)
        k >>= 1
    return result


def verify(rk: bytes, signature: bytes, message: bytes) -> bool:
    r, s = signature[:32], int.from_bytes(signature[32:], "little")
    if len(signature) != 64 or s >= Q:
        return False
    h = blake2b(r + rk + message, digest_size=64, person=b"Zcash_RedPallasH")
    c = int.from_bytes(h.digest(), "little") % Q
    return _mul(s, _decode(BASEPOINT)) == _add(_decode(r), _mul(c, _decode(rk)))
