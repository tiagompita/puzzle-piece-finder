"""Leitura rápida dos ``.npz`` do projeto (:mod:`src.projeto.npz`): os mesmos arrays que o ``numpy.load``, e um ficheiro estragado
ou a meio de ser escrito dá erro em vez de números errados."""

import zipfile

import numpy as np
import pytest

from src.projeto.npz import iter_npz, read_npz, write_npz


def _arrays():
	rng = np.random.default_rng(1)
	return {"P0001__contour_px": rng.integers(0, 900, (321, 1, 2)).astype(np.int32), "P0001__chords": rng.random(4),
			"P0001__ok": np.array(True), "P0002__cls": np.array("TBTB"), "vazio": np.zeros((0, 2), np.float32),
			"f": np.asfortranarray(rng.random((5, 7)).astype(np.float32)), "uint8": rng.integers(0, 255, (30, 40, 4)).astype(np.uint8)}


@pytest.mark.parametrize("save", [np.savez, np.savez_compressed])
def test_same_arrays_as_numpy(tmp_path, save):
	fp = str(tmp_path / "a.npz")
	save(fp, **_arrays())
	got = read_npz(fp)
	with np.load(fp, allow_pickle=False) as z:
		assert list(got) == z.files
		for k in z.files:
			assert got[k].dtype == z[k].dtype and got[k].shape == z[k].shape and np.array_equal(got[k], z[k]), k
			assert got[k].flags.writeable
	some = read_npz(fp, lambda k: k.startswith("P0001__"))
	assert sorted(some) == ["P0001__chords", "P0001__contour_px", "P0001__ok"]


def test_write_one_at_a_time_reads_back_the_same(tmp_path):
	fp, ref = str(tmp_path / "a.npz"), str(tmp_path / "b.npz")
	write_npz(fp, iter(_arrays().items()))
	np.savez_compressed(ref, **_arrays())
	with np.load(fp, allow_pickle=False) as a, np.load(ref, allow_pickle=False) as b:
		assert a.files == b.files and all(np.array_equal(a[k], b[k]) and a[k].dtype == b[k].dtype for k in b.files)
	assert [n for n, _ in iter_npz(fp, lambda n: n.startswith("P0001__"))] == ["P0001__contour_px", "P0001__chords", "P0001__ok"]


def test_broken_file_raises(tmp_path):
	fp = tmp_path / "a.npz"
	np.savez(fp, **_arrays())
	raw = fp.read_bytes()
	fp.write_bytes(raw[:len(raw) // 2])                                          # half written
	with pytest.raises((zipfile.BadZipFile, ValueError)):
		read_npz(str(fp))
	k = raw.find(b"\x93NUMPY") + 200
	fp.write_bytes(raw[:k] + bytes([raw[k] ^ 0xFF]) + raw[k + 1:])                 # one byte of an array changed
	with pytest.raises((zipfile.BadZipFile, ValueError)):
		read_npz(str(fp))


def test_objects_are_refused(tmp_path):
	fp = str(tmp_path / "o.npz")
	np.savez(fp, a=np.array([{"x": 1}], dtype=object))
	with pytest.raises(ValueError):
		read_npz(fp)
