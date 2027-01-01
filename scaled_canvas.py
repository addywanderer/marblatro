"""A drawing canvas that renders the board at the window's own zoom.

User request: "instead of rendering the board at a normal size and then resizing
it, render the board at the intended size so that the board does not look grainy
and made of pixels when zoomed in, or blurry when zoomed out."

The board's drawing code works in WORLD pixels: every square, block, marble and
particle is placed by the camera in the board's pixel space. Drawing all of that
at 1:1 into an off-screen surface and resampling the finished picture to the
window is what used to make a zoomed-in board grainy and a zoomed-out one soft.

``ScaledCanvas`` stands in for the window and fixes that at the source. Every
``pygame.draw`` primitive handed to it is rasterised straight onto the window
with its coordinates multiplied by the zoom, so a line is a line and a circle
stays round at any magnification. A picture that is BLITTED (a cached icon, a
shadow, a line of text) is either rebuilt at the zoom (see ui._blit_icon_art
and ui.font) or scaled when it lands (see _rasterise below).

At zoom 1.0 none of this is used: the board is drawn straight onto the window
exactly as it always was, so an unzoomed frame is unchanged.
"""

import contextlib
import math

import pygame

# The pygame.draw functions the board draws with — the ones a canvas rescales.
_DRAW_NAMES = ("arc", "circle", "ellipse", "line", "lines", "polygon", "rect")
_ORIGINAL_DRAW = {}

# The canvas the zoomed board is currently being drawn through, or None. The
# shared fonts read it (see ui.font) so text is rendered at the zoom's own
# resolution while the board is being drawn.
ACTIVE = None


@contextlib.contextmanager
def paused():
    """Suspend ACTIVE while a scratch picture that is not the board is drawn.

    A cached silhouette (see ui._silhouette_mask) is drawn once at the item's
    own 40px size, so it must be drawn with the shared fonts' ordinary faces
    even if it first happens to be built during a zoomed board's pass.
    """
    global ACTIVE
    previous = ACTIVE
    ACTIVE = None
    try:
        yield
    finally:
        ACTIVE = previous


# The zoom has no limit, so a coordinate far out on a deeply zoomed board can
# name a window pixel far past any window (or past what a pygame int holds).
# Anything this many pixels off the window is off-screen whatever the window is,
# so every converted coordinate is clamped to this: the drawing stays correct
# near the window and can never overflow. Stroke widths and radii clamp to the
# same ceiling — a stroke wider than that covers anything it is drawn on.
PIXEL_LIMIT = 1 << 24


def _clamp(value):
    return max(-PIXEL_LIMIT, min(PIXEL_LIMIT, value))


def pixel_point(point, scale, offset=(0, 0)):
    """A world point in window pixels at ``scale`` screen pixels per world px."""
    return (_clamp(offset[0] + round(point[0] * scale)),
            _clamp(offset[1] + round(point[1] * scale)))


def pixel_rect(rect, scale, offset=(0, 0)):
    """A world rect in window pixels, ROUNDED AT THE EDGES.

    Rounding each edge rather than the width keeps a run of neighbouring rects
    (board squares, shadow bands, tile cells) flush: no gap and no overlap
    between them at a fractional zoom.
    """
    try:
        x, y, width, height = rect.x, rect.y, rect.width, rect.height
    except AttributeError:
        x, y, width, height = rect
    left = _clamp(offset[0] + round(x * scale))
    top = _clamp(offset[1] + round(y * scale))
    return pygame.Rect(left, top,
                       _clamp(offset[0] + round((x + width) * scale)) - left,
                       _clamp(offset[1] + round((y + height) * scale)) - top)


def pixel_width(width, scale):
    """A stroke width in world pixels as whole window pixels (0 stays filled)."""
    width = int(width)
    if width <= 0:
        return 0
    return max(1, min(PIXEL_LIMIT, round(width * scale)))


def pixel_radius(radius, scale):
    """A circle radius in world pixels as a whole number of window pixels."""
    return _clamp(round(radius * scale))


class CrispText:
    """Text rendered at the window's resolution but measured in WORLD pixels.

    A font is rendered at the size the window shows it (see ui.font), so the
    glyphs are drawn at their real size instead of being enlarged — while the
    run still answers get_rect / get_width / get_height in world pixels, which
    is what the tile and card drawing around it lays out with. ``scale`` is the
    resolution the run was rasterised at; ``stretched`` marks a run that was
    rendered smaller than the zoom asks for (see ui._crisp_run) and so has to be
    stretched to the world pixels it stands for when it is blitted.
    """

    def __init__(self, surface, scale, stretched=False):
        self.surface = surface
        self.scale = float(scale)
        self.stretched = stretched

    def world_size(self):
        return (max(1, round(self.surface.get_width() / self.scale)),
                max(1, round(self.surface.get_height() / self.scale)))

    def get_size(self):
        return self.world_size()

    def get_width(self):
        return self.world_size()[0]

    def get_height(self):
        return self.world_size()[1]

    def get_rect(self, **kwargs):
        rect = pygame.Rect(0, 0, *self.world_size())
        for key, value in kwargs.items():
            setattr(rect, key, value)
        return rect

    def fitted(self, width, height):
        """A copy scaled to ``width`` x ``height`` world pixels."""
        size = (max(1, round(width * self.scale)),
                max(1, round(height * self.scale)))
        return CrispText(pygame.transform.smoothscale(self.surface, size),
                         self.scale)


class ScaledCanvas:
    """The window seen at a zoom: world-pixel drawing at ``scale`` screen px.

    ``target`` is the surface actually painted (the frame's screen surface),
    ``scale`` is Game.zoom and ``offset`` shifts everything by so many window
    pixels (the background's tiles use it to draw one piece of a tile at a
    time). The methods mirror the pygame.Surface ones the board's drawing calls
    (blit, fill, set_clip, get_clip, get_size), converting to window pixels on
    the way, and the patched pygame.draw functions scale every primitive drawn
    on it (see _install_draw_scaling).
    """

    def __init__(self, target, scale, offset=(0, 0)):
        self.target = target
        self.scale = float(scale)
        self.offset = (offset[0], offset[1])
        self._clip_world = None

    # ---- geometry ------------------------------------------------------
    def to_pixels(self, point):
        return pixel_point(point, self.scale, self.offset)

    def pixel_rect(self, rect):
        return pixel_rect(rect, self.scale, self.offset)

    def view_size(self):
        """The board's own size, in world pixels, that the window shows now."""
        return (max(1, round(self.target.get_width() / self.scale)),
                max(1, round(self.target.get_height() / self.scale)))

    # ---- the pygame.Surface the drawing code expects -------------------
    def blit(self, source, dest, area=None, special_flags=0):
        if isinstance(dest, pygame.Rect):
            dest = dest.topleft
        if isinstance(source, CrispText):
            return self._blit_text(source, dest, area, special_flags)
        bounds = _picture_bounds(source, area)
        return self._blit_world_picture(source, bounds, dest, special_flags)

    def _blit_text(self, run, dest, area, special_flags):
        """Blit a CrispText run at its own resolution, or stretched if capped."""
        if not run.stretched and run.scale == self.scale:
            return self.target.blit(
                run.surface, self.to_pixels(dest),
                None if area is None else self.pixel_rect(area),
                special_flags=special_flags)
        width, height = run.world_size()
        rect = self.pixel_rect((dest[0], dest[1], width, height))
        if rect.width <= 0 or rect.height <= 0:
            return pygame.Rect(0, 0, 0, 0)
        picture, landing = run.surface, rect
        if area is not None:
            ax, ay, aw, ah = (area.x, area.y, area.width, area.height) \
                if isinstance(area, pygame.Rect) else tuple(area)
            kx = run.surface.get_width() / max(1, width)
            ky = run.surface.get_height() / max(1, height)
            crop = pygame.Rect(round(ax * kx), round(ay * ky),
                               max(1, round(aw * kx)), max(1, round(ah * ky)))
            picture = run.surface.subsurface(
                crop.clip(run.surface.get_rect()))
            landing = pygame.Rect(
                rect.left + round(rect.width * ax / max(1, width)),
                rect.top + round(rect.height * ay / max(1, height)),
                max(1, round(rect.width * aw / max(1, width))),
                max(1, round(rect.height * ah / max(1, height))))
        picture = pygame.transform.smoothscale(
            picture, (landing.width, landing.height))
        return self.target.blit(picture, landing.topleft,
                                special_flags=special_flags)

    def _blit_world_picture(self, source, bounds, dest, special_flags):
        """Blit ``source`` (world pixels) at world ``dest`` at this zoom.

        The picture is rasterised at the zoom it is SHOWN at. When it is bigger
        than the window can hold at that zoom (a deeply zoomed-in shadow, or a
        whole-board layer) only the part that lands on the window is rasterised,
        so no zoom can allocate or resample a picture bigger than the window.
        """
        x, y, width, height = bounds
        if width <= 0 or height <= 0:
            return pygame.Rect(0, 0, 0, 0)
        ox, oy = self.offset
        left = ox + round(dest[0] * self.scale)
        top = oy + round(dest[1] * self.scale)
        right = ox + round((dest[0] + width) * self.scale)
        bottom = oy + round((dest[1] + height) * self.scale)
        window = self.target.get_rect()
        visible = window.clip(pygame.Rect(left, top, right - left, bottom - top))
        if visible.width <= 0 or visible.height <= 0:
            return pygame.Rect(0, 0, 0, 0)
        whole = (left, top, right, bottom) == (visible.left, visible.top,
                                               visible.right, visible.bottom)
        if whole and max(right - left, bottom - top) <= _RASTER_SIZE_LIMIT:
            picture = self._rasterise(source, bounds)
            return self.target.blit(picture, (left, top),
                                    special_flags=special_flags)
        return self._blit_cropped(source, bounds, (left, top, right, bottom),
                                  visible, special_flags)

    def _blit_cropped(self, source, bounds, place, visible, special_flags):
        """Rasterise and blit only the part of a world picture the window shows."""
        left, top, right, bottom = place
        x, y, width, height = bounds
        span_x, span_y = right - left, bottom - top
        # The source pixels the visible window covers, widened to whole source
        # pixels (a fractional source pixel has no raster of its own).
        sx0 = x + int(math.floor((visible.left - left) / span_x * width))
        sy0 = y + int(math.floor((visible.top - top) / span_y * height))
        sx1 = x + int(math.ceil((visible.right - left) / span_x * width))
        sy1 = y + int(math.ceil((visible.bottom - top) / span_y * height))
        sx0, sx1 = max(x, min(x + width, sx0)), max(x, min(x + width, sx1))
        sy0, sy1 = max(y, min(y + height, sy0)), max(y, min(y + height, sy1))
        if sx1 <= sx0 or sy1 <= sy0:
            return pygame.Rect(0, 0, 0, 0)
        crop = source.subsurface(pygame.Rect(sx0, sy0, sx1 - sx0, sy1 - sy0))
        # ...and where those source pixels land on the window.
        crop_left = round(left + (sx0 - x) / width * span_x)
        crop_top = round(top + (sy0 - y) / height * span_y)
        crop_right = round(left + (sx1 - x) / width * span_x)
        crop_bottom = round(top + (sy1 - y) / height * span_y)
        size = (max(1, crop_right - crop_left), max(1, crop_bottom - crop_top))
        picture = crop if size == crop.get_size() \
            else pygame.transform.smoothscale(crop, size)
        return self.target.blit(picture, (crop_left, crop_top),
                                special_flags=special_flags)

    def blits(self, sequence, doreturn=1):
        if not doreturn:
            for entry in sequence:
                self.blit(*entry)
            return None
        return [self.blit(*entry) for entry in sequence]

    def fill(self, color, rect=None, special_flags=0):
        if rect is None:
            return self.target.fill(color, None, special_flags=special_flags)
        pixels = self.pixel_rect(rect)
        if pixels.width <= 0 or pixels.height <= 0:
            return pygame.Rect(0, 0, 0, 0)
        return self.target.fill(color, pixels, special_flags=special_flags)

    def set_clip(self, rect):
        previous = self._clip_world
        self._clip_world = None if rect is None else pygame.Rect(rect)
        self.target.set_clip(None if rect is None
                             else self.pixel_rect(self._clip_world))
        return None if previous is None else previous.copy()

    def get_clip(self):
        return None if self._clip_world is None else self._clip_world.copy()

    def get_size(self):
        return self.view_size()

    def get_width(self):
        return self.view_size()[0]

    def get_height(self):
        return self.view_size()[1]

    def get_rect(self):
        return pygame.Rect(0, 0, *self.view_size())

    def __getattr__(self, name):
        return getattr(self.target, name)

    # ---- scratch layers and pre-rasterised pictures --------------------
    # The widest a scratch layer may be, in window pixels: the zoom has no
    # limit, so a deeply zoomed tile would otherwise name a layer bigger than
    # any window (and bigger than any memory). Past this the layer is drawn at
    # a smaller scale and stretched back when it is blitted (see blit_layer).
    LAYER_LIMIT = 4096

    def layer(self, world_size):
        """A transparent scratch layer covering ``world_size`` world pixels.

        Returns ``(pixels, canvas)``: the layer's pixel surface — to filter
        (invert, CRT) or blit back with blit_layer — and a canvas to draw on
        with world coordinates, so what is drawn on it is vector-sharp too.
        """
        scale = self.scale
        size = [max(1, round(world_size[0] * scale)),
                max(1, round(world_size[1] * scale))]
        biggest = max(size)
        if biggest > self.LAYER_LIMIT:
            scale *= self.LAYER_LIMIT / biggest
            size = [max(1, round(world_size[0] * scale)),
                    max(1, round(world_size[1] * scale))]
        pixels = pygame.Surface(size, pygame.SRCALPHA)
        return pixels, ScaledCanvas(pixels, scale)

    def blit_layer(self, pixels, world_rect):
        """Blit a scratch layer (see layer) over the world rect it covers."""
        target = self.pixel_rect(world_rect)
        return self.target.blit(self._fit_layer(pixels, target), target.topleft)

    def blit_layer_centered(self, pixels, world_size, center):
        """Blit a scratch layer of ``world_size`` world px centred on ``center``."""
        target = self.pixel_rect((center[0] - world_size[0] / 2,
                                  center[1] - world_size[1] / 2,
                                  world_size[0], world_size[1]))
        return self.target.blit(self._fit_layer(pixels, target), target.topleft)

    @staticmethod
    def _fit_layer(pixels, target):
        """``pixels`` at the size of the window rect it lands on (see layer)."""
        if pixels.get_size() == (target.width, target.height):
            return pixels
        return pygame.transform.smoothscale(
            pixels, (max(1, target.width), max(1, target.height)))

    def blit_pixels(self, pixels, dest):
        """Blit an already-rasterised picture at a world ``dest``, unscaled."""
        return self.target.blit(pixels, self.to_pixels(dest))

    def blit_pixels_centered(self, pixels, center):
        """Blit an already-rasterised picture centred on a world ``center``."""
        cx, cy = self.to_pixels(center)
        return self.target.blit(pixels, (cx - pixels.get_width() // 2,
                                         cy - pixels.get_height() // 2))

    def _rasterise(self, source, bounds):
        """``source`` — a picture drawn in world pixels — at this canvas's zoom."""
        key = (id(source), bounds, self.scale)
        cached = _RASTER_CACHE.get(key)
        if cached is not None and cached[0] is source:
            return cached[1]
        picture = source
        if bounds != (0, 0) + source.get_size():
            picture = source.subsurface(pygame.Rect(bounds))
        width, height = picture.get_size()
        size = (max(1, round(width * self.scale)),
                max(1, round(height * self.scale)))
        if size == (width, height):
            raster = picture.copy()
        else:
            raster = pygame.transform.smoothscale(picture, size)
        if len(_RASTER_CACHE) >= _RASTER_CACHE_LIMIT:
            _RASTER_CACHE.clear()
        # The source is kept beside the copy so its id cannot be reused while
        # the entry is cached.
        _RASTER_CACHE[key] = (source, raster)
        return raster


def _picture_bounds(source, area=None):
    """The source pixels of a blit: the whole picture, or its ``area``."""
    if area is None:
        return (0, 0) + source.get_size()
    if isinstance(area, pygame.Rect):
        return (area.x, area.y, area.width, area.height)
    x, y, width, height = area
    return (x, y, width, height)


# Blitted world-pixel pictures scaled for the current zoom. Cached because the
# same shadow or picture lands every frame; cleared when it grows past this.
_RASTER_CACHE = {}
_RASTER_CACHE_LIMIT = 256
# A picture bigger than this (in window pixels) is rasterised only where it
# lands on the window (see _blit_world_picture).
_RASTER_SIZE_LIMIT = 2048


# ---------------------------------------------------------------------------
# pygame.draw, scaled for a canvas
# ---------------------------------------------------------------------------

def _scaled_rect(surface, color, rect, width=0, *args, **kwargs):
    if isinstance(surface, ScaledCanvas):
        scale = surface.scale
        rect = surface.pixel_rect(rect)
        if rect.width <= 0 or rect.height <= 0:
            return None
        width = pixel_width(width, scale)
        args = tuple(pixel_width(value, scale)
                     if isinstance(value, (int, float)) and value > 0 else value
                     for value in args)
        if kwargs:
            kwargs = dict(kwargs)
            for name in ("border_radius", "border_top_left_radius",
                         "border_top_right_radius", "border_bottom_left_radius",
                         "border_bottom_right_radius"):
                if name in kwargs and kwargs[name] and kwargs[name] > 0:
                    kwargs[name] = pixel_radius(kwargs[name], scale)
        surface = surface.target
    return _ORIGINAL_DRAW["rect"](surface, color, rect, width, *args, **kwargs)


def _scaled_circle(surface, color, center, radius, width=0, *args, **kwargs):
    if isinstance(surface, ScaledCanvas):
        scale = surface.scale
        center = surface.to_pixels(center)
        radius = pixel_radius(radius, scale)
        if radius <= 0:
            return None
        width = pixel_width(width, scale)
        surface = surface.target
    return _ORIGINAL_DRAW["circle"](surface, color, center, radius, width,
                                    *args, **kwargs)


def _scaled_ellipse(surface, color, rect, width=0, *args, **kwargs):
    if isinstance(surface, ScaledCanvas):
        scale = surface.scale
        rect = surface.pixel_rect(rect)
        if rect.width <= 0 or rect.height <= 0:
            return None
        width = pixel_width(width, scale)
        surface = surface.target
    return _ORIGINAL_DRAW["ellipse"](surface, color, rect, width,
                                     *args, **kwargs)


def _stroke_width(width, scale):
    """A line/arc stroke: whole pixels, never thinner than one."""
    if width and width > 0:
        return max(1, min(PIXEL_LIMIT, round(width * scale)))
    return width


def _scaled_line(surface, color, start_pos, end_pos, width=1, *args, **kwargs):
    if isinstance(surface, ScaledCanvas):
        scale = surface.scale
        start_pos = surface.to_pixels(start_pos)
        end_pos = surface.to_pixels(end_pos)
        width = _stroke_width(width, scale)
        surface = surface.target
    return _ORIGINAL_DRAW["line"](surface, color, start_pos, end_pos, width,
                                  *args, **kwargs)


def _scaled_lines(surface, color, closed, points, width=1, *args, **kwargs):
    if isinstance(surface, ScaledCanvas):
        scale = surface.scale
        points = [surface.to_pixels(point) for point in points]
        if not points:
            return None
        width = _stroke_width(width, scale)
        surface = surface.target
    return _ORIGINAL_DRAW["lines"](surface, color, closed, points, width,
                                   *args, **kwargs)


def _scaled_polygon(surface, color, points, width=0, *args, **kwargs):
    if isinstance(surface, ScaledCanvas):
        scale = surface.scale
        points = [surface.to_pixels(point) for point in points]
        if len(points) < 3:
            return None
        width = pixel_width(width, scale)
        surface = surface.target
    return _ORIGINAL_DRAW["polygon"](surface, color, points, width,
                                     *args, **kwargs)


def _scaled_arc(surface, color, rect, start_angle, stop_angle, width=1,
                *args, **kwargs):
    if isinstance(surface, ScaledCanvas):
        scale = surface.scale
        rect = surface.pixel_rect(rect)
        if rect.width <= 0 or rect.height <= 0:
            return None
        width = _stroke_width(width, scale)
        surface = surface.target
    return _ORIGINAL_DRAW["arc"](surface, color, rect, start_angle, stop_angle,
                                 width, *args, **kwargs)


_SCALED_DRAW = {
    "rect": _scaled_rect,
    "circle": _scaled_circle,
    "ellipse": _scaled_ellipse,
    "line": _scaled_line,
    "lines": _scaled_lines,
    "polygon": _scaled_polygon,
    "arc": _scaled_arc,
}


def _install_draw_scaling():
    """Route pygame.draw through the scaled wrappers (once)."""
    if _ORIGINAL_DRAW:
        return
    for name in _DRAW_NAMES:
        _ORIGINAL_DRAW[name] = getattr(pygame.draw, name)
        setattr(pygame.draw, name, _SCALED_DRAW[name])


_install_draw_scaling()
