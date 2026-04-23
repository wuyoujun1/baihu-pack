"""Baihu dataset converter.

This module provides functionality for converting Baihu H5 files to
compressed MKV + HDF5 format, similar to vtouch-pack.
"""

from solarix_depot._baihu.converter import pack_baihu_dataset

__all__ = ["pack_baihu_dataset"]
