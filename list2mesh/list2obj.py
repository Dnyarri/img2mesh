#!/usr/bin/env python3

"""
========
list2obj
========
------------------------------------------------------------------------
Conversion of image heightfield to triangle mesh in Wavefront OBJ format
------------------------------------------------------------------------

Overview
---------

**list2obj** export module present function for converting images
and image-like nested lists to 3D triangle mesh height field,
and saving mesh thus obtained in Wavefront OBJ format
according to `B1. Object Files (.obj)`_ specification.

Usage
-----

::

    from list2mesh import list2obj
    list2obj(image3d, maxcolors, result_file_name, threshold, exact)

where:

- ``image3d``: image as list of lists of lists of int channel values;
- ``maxcolors``: maximum of channel value in ``image3d`` list (int),
  255 for 8 bit and 65535 for 16 bit input;
- ``result_file_name``: name of OBJ file to export;
- ``threshold``: local contrast threshold (maximal difference
  in 2x2 pixels area), above which geometry switch from №3 to №1;
- ``exact``: default ``False`` use reasonable output precision, while
  ``True`` simply dumps all the digits Python calculated regardless
  of their actual significance and meaning.

Reference
---------

`B1. Object Files (.obj)`_.

.. _B1. Object Files (.obj): https://paulbourke.net/dataformats/obj/obj_spec.pdf

-------------------
Main site: `The Toad's Slimy Mudhole`_

.. _The Toad's Slimy Mudhole: https://dnyarri.github.io

img2mesh Git repositories: `img2mesh@Github`_, `img2mesh@Gitflic`_.

.. _img2mesh@Github: https://github.com/Dnyarri/img2mesh

.. _img2mesh@Gitflic: https://gitflic.ru/project/dnyarri/img2mesh

"""

# History
# -------
# 1.0.0.0       Initial production release 14 Apr 2024.
# 1.9.1.0       Multiple changes lead to whole product update 1 Sep 2024.
#   Versioning set to MAINVERSION.MONTH_since_beginning_of_2024.DAY.subversion
# 1.13.4.0      Rewritten from standalone img2obj to module list2obj.
# 3.14.15.1     Mesh geometry completely changed to ver. 3.
# 3.19.8.1      Clipping zero or transparent pixels.
# 3.20.1.9      Since pyramid top is exactly in the middle,
#   interpolation replaced with average to speed things up.
# 3.21.19.19    New mesh geometry ver. 3+, combining ver. 3 and ver. 1,
#   depending on neighbour differences threshold.
#   Threshold set ad hoc and needs more experiments.
# 3.22.3.7  Writing main object changed from .writelines to
#   per pyramid write(''.join(list)), ca. 20% speedup.
# 3.23.13.13    All docstrings go to ReST.
# 3.26.10.10    Pixel reading scheme changed.
# 3.27.10.10    Turned to per row output to increase buffer.
# 4.28.1.8      Geometry №4 with clearer rendering and less artifacts.
# 4.31.17.11    Separate precision for x, y and z.
#   Default threshold changed, based on usage experience.
# 4.32.28.18    Option "exact" added for output either formatted
#   reasonable precision values or all digits as to sys.float_info.dig.

__author__ = 'Ilya Razmanov'
__copyright__ = '(c) 2024-2026 Ilya Razmanov'
__credits__ = 'Ilya Razmanov'
__license__ = 'unlicense'
__version__ = '4.32.28.18'  # 28 Aug 2026
__maintainer__ = 'Ilya Razmanov'
__email__ = 'ilyarazmanov@gmail.com'
__status__ = 'Production'

from sys import float_info
from time import strftime


def list2obj(image3d: list[list[list[int]]], maxcolors: int, resultfilename: str, threshold: float = 0.03, exact: bool = False) -> None:
    """Convert image (nested list) to Wavefront OBJ triangle mesh file.

    :param image3d: image as list of lists of lists of int channel values;
    :type image3d: list[list[list[int]]
    :param int maxcolors: maximum of channel value in ``image3d`` list (int),
        255 for 8 bit and 65535 for 16 bit input;
    :param str resultfilename: name of OBJ file to export;
    :param float threshold: local contrast threshold (maximal brightness
        difference in 2x2 pixels area), above which geometry switch
        from smooth №3 to sharp №1;
    :param bool exact: whether to output all the digits Python may provide, or
        use reasonable output precision.

    """

    # ↓ Determining image size
    Y, X, Z = (len(image3d), len(image3d[0]), len(image3d[0][0]))

    """ ╔═══════════════╗
        ║ src functions ║
        ╚═══════════════╝ """

    def _pixel(x: float, y: float) -> list[float]:
        """Getting whole pixel from image list, force repeat edge
        instead of out of range. Returns list[channel,] for pixel(x, y).

        .. warning:: Coordinate system mirrored against Y!"""

        cx = min((X - 1), max(0, int(x)))
        cy = min((Y - 1), max(0, int(Y - 1 - y)))
        pixelvalue = image3d[cy][cx]
        return pixelvalue

    def _src_lum(x: float, y: float) -> float:
        """Returns brightness of pixel(x, y), multiplied by opacity if exists, normalized to 0..1 range."""

        if Z == 1:  # L
            l = _pixel(x, y)[0]
            return l / maxcolors
        if Z == 2:  # LA, multiply L by A. A = 0 is transparent, a = maxcolors is opaque
            l, a = _pixel(x, y)
            la = l * a / maxcolors
            return la / maxcolors
        if Z == 3:  # RGB
            r, g, b = _pixel(x, y)
            l = 0.298936021293775 * r + 0.587043074451121 * g + 0.114020904255103 * b
            return l / maxcolors
        if Z > 3:  # RGBA, multiply calculated L by A.
            r, g, b, a = _pixel(x, y)
            l = 0.298936021293775 * r + 0.587043074451121 * g + 0.114020904255103 * b
            la = l * a / maxcolors
            return la / maxcolors

    def _src_lum_blin(x: float, y: float) -> float:
        """Based on _src_lum above, but returns bilinearly interpolated brightness of pixel(x, y)."""

        fx = float(x)  # Force float input coordinates for interpolation
        fy = float(y)

        # ↓ Neighbor pixels coordinates (square corners x0,y0; x1,y0; x0,y1; x1,y1)
        x0 = int(x)
        x1 = x0 + 1
        y0 = int(y)
        y1 = y0 + 1

        # ↓ Reading corners _src_lum (see _src_lum above) and interpolating
        channelvalue = _src_lum(x0, y0) * (x1 - fx) * (y1 - fy) + _src_lum(x0, y1) * (x1 - fx) * (fy - y0) + _src_lum(x1, y0) * (fx - x0) * (y1 - fy) + _src_lum(x1, y1) * (fx - x0) * (fy - y0)

        return channelvalue

    """ ╔══════════════════╗
        ║ Writing OBJ file ║
        ╚══════════════════╝ """

    # ↓ Float output precision.
    #   Maximal precision for Python float normally is
    #   sys.float_info.dig = 15
    #   however for 16-bit images 7 is enough.
    if exact:
        PRECISION_X = PRECISION_Y = PRECISION_Z = f'{float_info.dig}f'
    else:
        PRECISION_X = PRECISION_Y = PRECISION_Z = '7f'

    # ↓ Global positioning and scaling to tweak.
    X_OFFSET = -0.5 * (X - 1.0)  # To be added BEFORE rescaling to center object.
    Y_OFFSET = -0.5 * (Y - 1.0)  # To be added BEFORE rescaling to center object
    XY_RESCALE = 1.0 / (max(X, Y) - 1.0)  # To fit object into 1,1,1 cube

    def _x_out(x: int, shift: float) -> float:
        """Recalculate source x to result x."""
        return XY_RESCALE * (x + shift + X_OFFSET)

    def _y_out(y: int, shift: float) -> float:
        """Recalculate source y to result y."""
        return XY_RESCALE * (y + shift + Y_OFFSET)

    # ↓ Opening output file.
    resultfile = open(resultfilename, 'w')  # noqa: SIM115

    """ ╒════════════╕
        │ OBJ header │
        └────────────┘ """
    resultfile.write(
        f'# Generated by {f"{__name__}".rpartition(".")[2]} v. {__version__} at {strftime("%d %b %Y %H:%M:%S")}\n# Suggested axes: Z up, Y forward\n# Source image width {X} px, height {Y} px, {maxcolors + 1} colors per channel\n# Geometry switch threshold: {threshold}\n'
    )

    resultfile.write('o pryanik_nepechatnyj\n')  # opening object

    """ ╒══════╕
        │ Mesh │
        └──────┘ """

    v1 = v2 = v3 = v4 = 0.0  # Not needed for Python but Ruff gets mad without it.

    for y in range(Y - 1):
        row = []  # Starting a row of pyramids.
        for x in range(X - 1):
            if x > 0:
                v1 = v2
                v4 = v3
                v2 = _src_lum(x + 1, y)
                v3 = _src_lum(x + 1, y + 1)
            else:
                v1 = _src_lum(x, y)
                v2 = _src_lum(x + 1, y)
                v3 = _src_lum(x + 1, y + 1)
                v4 = _src_lum(x, y + 1)

            # ↓ Finally going to build a pyramid!
            #   Triangles are described clockwise;
            #   remember of mirroring in `_pixel`.
            pyramid = []
            done = False  # True when pyramid was written

            # ↓ Switch between geometry №1 and №3.
            #   Threshold set ad hoc and is subject to change.
            if (max(v1, v2, v3, v4) - min(v1, v2, v3, v4)) > threshold:  # Geometry №1
                if abs(v1 - v3) > abs(v2 - v4):
                    if (v1 + v2 + v4) > (0.5 / maxcolors):  # triangle 1-2-4
                        pyramid.extend(
                            [
                                f'v {f"{_x_out(x, 0):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v1:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                                f'v {f"{_x_out(x, 1):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v2:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                                f'v {f"{_x_out(x, 0):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 1):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v4:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                                'f -3 -2 -1\n',
                            ]
                        )  # ↑ triangle 1-2-4
                    if (v2 + v3 + v4) > (0.5 / maxcolors):  # triangle 2-3-4
                        pyramid.extend(
                            [
                                f'v {f"{_x_out(x, 1):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v2:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                                f'v {f"{_x_out(x, 1):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 1):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v3:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                                f'v {f"{_x_out(x, 0):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 1):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v4:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                                'f -3 -2 -1\n',
                            ]
                        )  # ↑ triangle 2-3-4
                    done = True
                if abs(v1 - v3) < abs(v2 - v4):
                    if (v1 + v2 + v3) > (0.5 / maxcolors):  # triangle 1-2-3
                        pyramid.extend(
                            [
                                f'v {f"{_x_out(x, 0):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v1:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                                f'v {f"{_x_out(x, 1):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v2:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                                f'v {f"{_x_out(x, 1):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 1):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v3:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                                'f -3 -2 -1\n',
                            ]
                        )  # ↑ triangle 1-2-3
                    if (v1 + v3 + v4) > (0.5 / maxcolors):  # triangle 1-3-4
                        pyramid.extend(
                            [
                                f'v {f"{_x_out(x, 0):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v1:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                                f'v {f"{_x_out(x, 1):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 1):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v3:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                                f'v {f"{_x_out(x, 0):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 1):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v4:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                                'f -3 -2 -1\n',
                            ]
                        )  # ↑ triangle 1-3-4
                    done = True
            if not done:  # Geometry №3
                v0 = (v1 + v2 + v3 + v4) / 4  # ⊠ center value is average

                if (v1 + v2 + v0) > (0.5 / maxcolors):  # triangle 1-2-0
                    pyramid.extend(
                        [
                            f'v {f"{_x_out(x, 0):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v1:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                            f'v {f"{_x_out(x, 1):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v2:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                            f'v {f"{_x_out(x, 0.5):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0.5):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v0:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                            'f -3 -2 -1\n',
                        ]
                    )  # ↑ triangle 1-2-0
                if (v0 + v2 + v3) > (0.5 / maxcolors):  # triangle 2-3-0
                    pyramid.extend(
                        [
                            f'v {f"{_x_out(x, 1):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v2:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                            f'v {f"{_x_out(x, 1):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 1):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v3:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                            f'v {f"{_x_out(x, 0.5):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0.5):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v0:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                            'f -3 -2 -1\n',
                        ]
                    )  # ↑ triangle 2-3-0
                if (v0 + v3 + v4) > (0.5 / maxcolors):  # triangle 3-4-0
                    pyramid.extend(
                        [
                            f'v {f"{_x_out(x, 1):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 1):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v3:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                            f'v {f"{_x_out(x, 0):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 1):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v4:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                            f'v {f"{_x_out(x, 0.5):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0.5):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v0:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                            'f -3 -2 -1\n',
                        ]
                    )  # ↑ triangle 3-4-0
                if (v0 + v1 + v4) > (0.5 / maxcolors):  # triangle 4-1-0
                    pyramid.extend(
                        [
                            f'v {f"{_x_out(x, 0):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 1):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v4:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                            f'v {f"{_x_out(x, 0):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v1:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                            f'v {f"{_x_out(x, 0.5):.{PRECISION_X}}".rstrip("0").rstrip(".")} {f"{_y_out(y, 0.5):.{PRECISION_Y}}".rstrip("0").rstrip(".")} {f"{v0:.{PRECISION_Z}}".rstrip("0").rstrip(".")}\n',
                            'f -3 -2 -1\n',
                        ]
                    )  # ↑ triangle 4-1-0

            # ↓ Construction complete.
            #   Pyramid completed and ready to place.
            #   AVE ME!
            row.extend(pyramid)
        # ↓ Flushing a row to file.
        resultfile.write(''.join(row))

    resultfile.write('# end pryanik_nepechatnyj')  # closing object

    # ↓ Closing output file.
    resultfile.close()


# ↓ Dummy stub for standalone execution attempt
if __name__ == '__main__':
    print('Module to be imported, not run as standalone.')
