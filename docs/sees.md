# Camera

Your device has a camera? One function that takes a photo is enough, and people can ask about what is in front of it.

```python
@robot.sees
def look():
    return camera.capture()  # the bytes of a JPEG, a PNG or a WebP
```

```ts
robot.sees(() => camera.jpeg()); // the bytes of a JPEG, a PNG or a WebP
```

```cpp
robot.sees([&] { return camera.jpeg(); });  // the bytes, in a std::vector
```

```c
static void look(ChrystyCall *call, void *data) {
  size_t length;
  const void *jpeg = camera_jpeg(&length);  // the bytes of a JPEG
  chrysty_photo(call, jpeg, length);
}

// In main():
chrysty_sees(robot, look, NULL);
```

> What is wrong with this plant?

It takes one photo, looks at it, and answers: "The leaves are yellow at the edges. It gets too much water."

## The camera of its computer

A webcam, or the camera of a Raspberry Pi, needs no function. The program you copy from **Code** has this line already:

| | |
| --- | --- |
| Python | `robot.sees()` |
| TypeScript | `robot.sees();` |
| C++ | `robot.sees();` |
| C | `chrysty_sees(robot, NULL, NULL);` |

It has two? `robot.sees(1)` takes the second one, in Python and in TypeScript. In every language the setting
`CHRYSTY_CAMERA` does the same, and takes a picture too, to try it with. On Windows a camera has a name, not a number.
[What your computer needs for it](face.md#what-your-computer-needs).

## Only when a question needs it

There is no film, and nobody watches. A photo is taken when an answer needs one, and only that photo leaves your device.
Somebody who [bought your device](devices.md) is asked once, before the first photo, and can take that yes back.

## Good photos

- **Size**: 512 KB at most. 1,024 pixels wide is plenty.
- **With OpenCV**: `return cv2.imencode(".jpg", frame)[1].tobytes()` in Python,
  `std::vector<uchar> jpeg; cv::imencode(".jpg", frame, jpeg); return jpeg;` in C++.
- **With ROS 2**: keep the newest `CompressedImage`, and `return bytes(image.data)`.
- **Your own code uses the camera already?** Give its newest picture. A camera can rarely be opened twice.

## To watch all the time

"Count my squats." "Tell me when the baby wakes up." Photos are the wrong way for that. In Python your device can look
[by itself](senses.md), with no internet and at no cost: its pictures never leave it.
