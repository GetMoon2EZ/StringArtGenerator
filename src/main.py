import sys
import argparse
from PIL import Image
import math
import logging
import time
from enum import Enum

class NailDisposition(str, Enum):
    CIRCLE = 'circle'
    SQUARE = 'square'

    def __str__(self) -> str:
        return str(self.value)

DEFAULT_NAIL_COUNT = 300
DEFAULT_LINE_COUNT = 3000
DEFAULT_CANVAS_HEIGHT = 600
DEFAULT_CANVAS_WIDTH = 600
DEFAULT_NAIL_DISPOSITION = NailDisposition.CIRCLE
DEFAULT_THREAD_OPACITY = 10

WHITE = 255
BLACK = 0
DEFAULT_CANVAS_BG_COLOR = WHITE
DEFAULT_CANVAS_NAIL_COLOR = BLACK

class Pixel:
    x: int
    y: int

    def __init__(self, x: int, y: int):
        self.x = x
        self.y = y

class Coordinates:
    x: float
    y: float

    def __init__(self, x: float, y: float):
        self.x = x
        self.y = y

    def __repr__(self):
        return f"({self.x}, {self.y})"

    def __hash__(self):
        return hash((self.x, self.y))

class GrayPixel(Pixel):
    color: int

    def __init__(self, x: int, y: int, color: int):
        super().__init__(x, y)
        self.setColor(color)

    def setColor(self, color: int):
        self.color = color

    def getColor(self) -> int:
        return self.color

    def __repr__(self) -> str:
        return f"({self.x}, {self.y}) => {self.color}"

class StringArtImage:
    width: int
    height: int
    thread_color = int
    nails: [Coordinates]
    _nail_count: int
    _nail_disposition: NailDisposition
    _lines: {(Coordinates, Coordinates): [GrayPixel]}
    _pixel_to_lines: {GrayPixel: [[GrayPixel]]}

    def __init__(self, source_image: Image, nail_count: int, nail_disposition: NailDisposition, nail_color, thread_color: int = WHITE):
        # Convert to grayscale
        self.image = source_image.convert('L')
        self.width = self.image.width
        self.height = self.image.height
        self.pixels = [GrayPixel(x, y, self.image.getpixel((x, y))) for y in range(self.image.height) for x in range(self.image.width)]
        self._nail_count = nail_count
        self._nail_disposition = nail_disposition
        self._pixel_to_lines = {}
        self.thread_color = thread_color

        self.nails = self.__calculateNails()
        for nail in self.nails:
            self.setPixel(int(round(nail.x)), int(round(nail.y)), nail_color)

        self._lines = {}

    def render(self):
        img = Image.new('L', (self.width, self.height))
        img.putdata([pixel.getColor() for pixel in self.pixels])
        img.show()

    def show(self):
        self.image.show()

    def getNailCount(self) -> int:
        return self._nail_count

    def getNailDisposition(self) -> NailDisposition:
        return self._nail_disposition

    def setPixel(self, x: int, y: int, color: int):
        pixel = self.getPixel(x, y)
        pixel.setColor(color)

        if color == self.thread_color:
            # Remove this pixel from further calculations
            for line_coords in self._pixel_to_lines.get(pixel, []):
                try:
                    self._lines.get(line_coords, None).remove(pixel)
                except ValueError:
                    pass

    def getPixel(self, x: int, y: int) -> GrayPixel:
        return self.pixels[x + y * self.width]

    def calculateLineDarkness(self, line: [GrayPixel]) -> int:
        darkness = 0
        for pixel in line:
            darkness += 255 - pixel.getColor()

        return darkness

    def getPixelsBetweenPoints(self, start_coords: Coordinates, end_coords: Coordinates) -> [GrayPixel]:
        pixels = self._lines.get((start_coords, end_coords), None)
        if pixels is not None:
            return pixels
        pixels = set()

        # Find all the pixels in the image that intersect with the line that goes from start_coords to end_coords
        dx = end_coords.x - start_coords.x
        dy = end_coords.y - start_coords.y

        steps = int(max(abs(dx), abs(dy)))

        if steps == 0:
            # start_coords and end_coords are the same point
            return []

        x_inc = dx / steps
        y_inc = dy / steps

        x = start_coords.x
        y = start_coords.y

        for _ in range(steps + 1):
            pixel = self.getPixel(int(round(x)), int(round(y)))
            pixels.add(pixel)
            x += x_inc
            y += y_inc

        pixels = list(pixels)

        self.__addToCache(start_coords, end_coords, pixels)
        return pixels

    def __calculateNails(self) -> [Coordinates]:
        match self._nail_disposition:
            case NailDisposition.CIRCLE:
                return self.__calculateNailsCircle()
            case NailDisposition.SQUARE:
                return self.__calculateNailsSquare()
            case _:
                logging.critical("Invalid nail disposition")
                sys.exit(1)

    def __calculateNailsCircle(self) -> [Coordinates]:
        if self.image.width != self.image.height:
            logging.critical(f"Circle nails disposition is only possible square image !")
            sys.exit(1)

        # Calculate the coordinates of the nails
        center = Coordinates((self.image.width / 2), (self.image.height / 2))
        radius = self.image.width / 2
        logging.debug(f"Center: {center}")

        # Calculate the angle (theta) formed between the center and 2 consecutive nails
        theta = 2 * math.pi / self._nail_count
        logging.debug(f"Theta: {theta}rad")

        # Starting at height = 0 and width = px_width / 2 place a nail, rotate, place another nail etc...
        nail_coords = []
        for i in range(self._nail_count):
            # Multiply the angle by -1 because we rotate clockwise in our numbering (same as substracting 2 pi)
            # Add pi/2 because we start at the top of the image
            current_nail_angle = (theta * i + (math.pi / 2)) + math.pi
            current_nail_x = center.x + (math.cos(current_nail_angle) * (radius - 1))
            current_nail_y = center.y + (math.sin(current_nail_angle) * (radius - 1))
            nail_coords.append(Coordinates(current_nail_x, current_nail_y))
        return nail_coords

    def __calculateNailsSquare(self) -> [Coordinates]:
        nail_coords = [Coordinates(0, 0) for _ in range(self._nail_count)]

        nails_per_side = self._nail_count / 4
        if nails_per_side % 1 != 0:
            logging.critical(f"Square nails disposition is only possible with a number of nails that is divisible by 4, {self._nail_count} is not !")
            sys.exit(1)

        nails_per_side = int(nails_per_side)
        width = self.image.width - 1
        height = self.image.height - 1
        width_spacing = width / nails_per_side
        height_spacing = height / nails_per_side

        for i in range(nails_per_side):
            # Start with the top nails (top left to top right)
            nail_coords[i] = Coordinates(i * width_spacing, 0)
            # Then the right nails (top right to bottom right)
            nail_coords[i + nails_per_side] = Coordinates(width, i * height_spacing)
            # Then the bottom nails (bottom right to bottom left)
            nail_coords[i + 2 * nails_per_side] = Coordinates(width - (i * width_spacing), height)
            # Then the left nails (bottom left to top left)
            nail_coords[i + 3 * nails_per_side] = Coordinates(0, height - (i * height_spacing))

        return nail_coords

    def __addToCache(self, start_coords: Coordinates, end_coords: Coordinates, pixels: [GrayPixel]):
        # Remove pixels that are at thread color to avoid useless loops
        pixels = list(filter(lambda px: px.getColor() != self.thread_color, pixels))

        # Cache the pixels of this line to avoid future calculations
        self._lines[(start_coords, end_coords)] = pixels

        for pixel in pixels:
            lines_with_pixel = self._pixel_to_lines.get(pixel, [])
            lines_with_pixel.append((start_coords, end_coords))
            self._pixel_to_lines[pixel] = lines_with_pixel

class StringArtCanvas(StringArtImage):
    def __init__(self, nail_count: int, nail_disposition: NailDisposition, px_width: int, px_height: int, bg_color, nail_color):
        # Create an image with the nails
        self.image = Image.new("L", (px_width, px_height), bg_color)
        super().__init__(self.image, nail_count, nail_disposition, nail_color, BLACK)

class StringArtGenerator:
    source_image_path: str
    line_count: int
    nail_count: int
    nail_disposition: NailDisposition
    thread_opacity: int

    work_image: StringArtImage
    canvas: StringArtCanvas

    def __init__(
        self,
        source_image_path: str,
        line_count: int,
        nail_count: int,
        nail_disposition: NailDisposition,
        nail_color,
        thread_opacity: int,
        canvas_px_width: int,
        canvas_px_height: int,
        canvas_bg_color,
    ):
        self.source_image_path = source_image_path
        self.line_count = line_count
        self.nail_count = nail_count
        self.nail_disposition = nail_disposition
        self.thread_opacity = thread_opacity

        self.work_image = StringArtImage(
            Image.open(self.source_image_path),
            self.nail_count,
            self.nail_disposition,
            nail_color,
        )

        self.canvas = StringArtCanvas(
            self.nail_count,
            nail_disposition,
            canvas_px_width,
            canvas_px_height,
            canvas_bg_color,
            nail_color,
        )

    def showCanvas(self):
        self.canvas.render()

    def showSourceImage(self):
        Image.open(self.source_image_path).show()

    def showWorkImage(self):
        self.work_image.render()

    def generate(self):
        start = self.__get_starting_nail()
        start_time = time.time()

        for n_line in range(1, self.line_count + 1):
            if n_line % 100 == 0:
                logging.debug(f"Current line: {n_line}")

            max_darkness = 0
            end = start
            for end_nail in range(self.nail_count):
                line = self.work_image.getPixelsBetweenPoints(self.work_image.nails[start], self.work_image.nails[end_nail])
                line_darkness = self.work_image.calculateLineDarkness(line)
                if max_darkness < line_darkness:
                    max_darkness = line_darkness
                    darkest_line = line
                    end = end_nail

            if max_darkness == 0:
                logging.info(f"Exiting after {n_line} lines, we are done")
                break

            for pixel in darkest_line:
                val = pixel.getColor()
                self.work_image.setPixel(pixel.x, pixel.y, min(val + self.thread_opacity, 255))

            canvas_line = self.canvas.getPixelsBetweenPoints(self.canvas.nails[start], self.canvas.nails[end])
            for pixel in canvas_line:
                val = pixel.getColor()
                self.canvas.setPixel(pixel.x, pixel.y, max(val - self.thread_opacity, 0))
            start = end

        logging.debug(f"Total calculation: {time.time() - start_time} seconds")

    def __get_starting_nail(self) -> int:
        start_time = time.time()

        # Find the darkest line between two points
        max_darkness = -1
        start = self.work_image.nails[0]
        # This is the first line, then we won't need double for loops
        for (start_nail, start_coords) in enumerate(self.work_image.nails):
            for end_nail in range(start_nail + 1, self.work_image.getNailCount()):
                end_coords = self.work_image.nails[end_nail]

                line = self.work_image.getPixelsBetweenPoints(start_coords, end_coords)
                line_darkness = self.work_image.calculateLineDarkness(line)
                if max_darkness < line_darkness:
                    max_darkness = line_darkness
                    start = start_nail

        end_time = time.time()
        logging.debug(f"Starting nail: {start}")
        logging.debug(f"Calculation took: {end_time - start_time} seconds")
        return start

def main() -> int:
    """Generate the string art from an image"""
    logging.basicConfig(level=logging.DEBUG)

    parser = argparse.ArgumentParser(
        prog='StringArtGenerator',
        description='Converts an image into a list of steps to reproduce it using a string a nails',
    )
    parser.add_argument('-i', '--image', required=True, help="Path to the image to convert into string art")
    parser.add_argument('-p', '--preview', action='store_true', help="Generate a preview of the result")
    parser.add_argument('-n', '--nail-count', type=int, help="Number of nails on the canvas", default=DEFAULT_NAIL_COUNT)
    parser.add_argument('-l', '--line-count', type=int, help="Number of lines to draw", default=DEFAULT_LINE_COUNT)
    parser.add_argument('-d', '--disposition', choices=NailDisposition, help="Nail disposition", default=DEFAULT_NAIL_DISPOSITION)
    parser.add_argument('-w', '--width', type=int, help="Width (in pixels) of the output image", default=DEFAULT_CANVAS_WIDTH)
    parser.add_argument('-g', '--height', type=int, help="Height (in pixels) of the output image", default=DEFAULT_CANVAS_HEIGHT)
    parser.add_argument('-o', '--thread-opacity', type=int, metavar='int', choices=range(1, 256), help="Opacity of the thread (after how many overlaps will the line be black) [1-255]", default=DEFAULT_THREAD_OPACITY)

    #TODO
    # String color selection
    # Background color selection
    # GUI

    args = parser.parse_args()
    args.thread_opacity = round(255 / args.thread_opacity)
    logging.debug(f"Args: {args}")

    # Crop the image to a square
    # TODO: For now we assume the image is a square

    solver = StringArtGenerator(
        source_image_path = args.image,
        line_count = args.line_count,
        nail_count = args.nail_count,
        nail_disposition = args.disposition,
        nail_color = DEFAULT_CANVAS_NAIL_COLOR,
        thread_opacity = args.thread_opacity,
        canvas_px_width = args.width,
        canvas_px_height = args.height,
        canvas_bg_color = DEFAULT_CANVAS_BG_COLOR,
    )

    solver.showSourceImage()
    solver.generate()
    solver.showCanvas()
    solver.showWorkImage()

    return 0

if __name__ == '__main__':
    sys.exit(main())
