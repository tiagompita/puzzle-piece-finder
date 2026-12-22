"""Reading many small arrays of an ``.npz`` fast (2026-12-22).

``numpy.load`` opens the zip member of each array through four layers of Python and parses its header with
``ast.literal_eval``: ≈ 0.25 ms per array, whatever its size. The project keeps some 25 small arrays per piece, so the first
ranking after the start spent 15 of its 25 s there. :func:`read_npz` reads the file once and takes each array straight from
the bytes, with the parsed headers remembered (there are a few hundred different ones): the same arrays, ≈ 8 times faster."""

from __future__ import annotations

import io
import struct
import zipfile
import zlib
from typing import Callable, Iterable, Iterator, Optional

import numpy as np

__all__ = ["read_npz", "iter_npz", "write_npz"]

_HEADERS: dict = {}              # header bytes of the .npy format -> (dtype, shape, Fortran order)
_LOCAL = struct.Struct("<4s5H3I2H")          # local file header of a zip member


def _header(raw: bytes, major: int) -> tuple:
	h = _HEADERS.get(raw)
	if h is None:
		f = io.BytesIO(raw)
		shape, fortran, dtype = (np.lib.format.read_array_header_1_0 if major == 1 else np.lib.format.read_array_header_2_0)(f)
		h = (dtype, shape, fortran)
		if len(_HEADERS) > 4096:
			_HEADERS.clear()
		_HEADERS[raw] = h
	return h


def _array(data: bytes) -> np.ndarray:
	"""The array of the bytes of a ``.npy`` file (writable, as ``numpy.load`` gives it)."""
	if data[:6] != b"\x93NUMPY":
		raise ValueError("não é um ficheiro .npy")
	major = data[6]
	if major not in (1, 2):
		return np.load(io.BytesIO(data), allow_pickle=False)
	n = 10 + int.from_bytes(data[8:10], "little") if major == 1 else 12 + int.from_bytes(data[8:12], "little")
	dtype, shape, fortran = _header(data[8:n], major)
	if dtype.hasobject:
		raise ValueError("Object arrays cannot be loaded when allow_pickle=False")
	count = int(np.prod(shape, dtype=np.int64))
	if len(data) - n != count * dtype.itemsize:
		raise ValueError(f"ficheiro .npy incompleto: {len(data) - n} bytes para {count} valores")
	if count == 0:
		return np.empty(shape, dtype, order="F" if fortran else "C")
	a = np.frombuffer(data, dtype, count, n).copy()
	return a.reshape(shape, order="F") if fortran else a.reshape(shape)


def iter_npz(path: str, want: Optional[Callable[[str], bool]] = None) -> Iterator[tuple]:
	""":func:`read_npz` one ``(name, array)`` at a time: for a file whose arrays do not have to be in memory together."""
	with open(path, "rb") as f:
		buf = f.read()
	with zipfile.ZipFile(io.BytesIO(buf)) as z:
		for i in z.infolist():
			name = i.filename[:-4] if i.filename.endswith(".npy") else i.filename
			if want is not None and not want(name):
				continue
			if i.flag_bits & 0x1 or i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
				yield name, _array(z.read(i))
				continue
			h = _LOCAL.unpack_from(buf, i.header_offset)
			if h[0] != b"PK\x03\x04":
				raise zipfile.BadZipFile(f"cabeçalho inválido de {i.filename}")
			a = i.header_offset + _LOCAL.size + h[9] + h[10]
			raw = buf[a:a + i.compress_size]
			try:
				data = raw if i.compress_type == zipfile.ZIP_STORED else zlib.decompress(raw, -15, max(1, i.file_size))
			except zlib.error as e:
				raise zipfile.BadZipFile(f"{i.filename}: {e}") from None
			if len(data) != i.file_size or zlib.crc32(data) != i.CRC:
				raise zipfile.BadZipFile(f"Bad CRC-32 for file {i.filename!r}")
			yield name, _array(data)


def read_npz(path: str, want: Optional[Callable[[str], bool]] = None) -> dict:
	"""``{name: array}`` of the ``.npz`` at ``path``, only the names ``want`` accepts (None = all), equal to
	``numpy.load(path, allow_pickle=False)``. A broken or half-written file raises (``zipfile.BadZipFile``, ``ValueError``)."""
	return dict(iter_npz(path, want))


def write_npz(path: str, items: Iterable[tuple]) -> None:
	"""``numpy.savez_compressed`` of the ``(name, array)`` of ``items``, one at a time (never all in memory together)."""
	with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
		for name, a in items:
			with z.open(name + ".npy", "w", force_zip64=True) as f:
				np.lib.format.write_array(f, np.asanyarray(a), allow_pickle=False)
