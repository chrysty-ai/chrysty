# Environments

Try a project before there is a device. Each environment is a simulator: a place, and a device in it that has functions and sensors.

![A new project: a field for what you want to build, and four environments: Home, Street, Desk and Custom device.](images/new-project.webp)

You choose one when you create a project, and another one later, above the preview.

| Environment | What is there | For |
| --- | --- | --- |
| **Home** | Four rooms, a door, lights, heating, a fridge and a charger | Home robots, speakers, everything in a house |
| **Street** | A road, a traffic light, people on foot, day and night, five addresses | Delivery robots, vehicles |
| **Desk** | A small companion with a face, a light and a head that moves | Companions, toys, lamps |
| **Custom device** | What you describe | Everything else |

## What each one has

| Environment | Functions | Sensors and events |
| --- | --- | --- |
| **Home** | `drive`, `charge`, `lights`, `heating`, `open_door`, `close_door` | Battery, room, temperature, fridge, front door |
| **Street** | `drive_to`, `open_lid`, `close_lid`, `headlights`, `horn`, `speed_limit` | Battery, place, speed, traffic light, obstacle, parcel. It tells when somebody blocks its way |
| **Desk** | `look`, `face`, `light`, `nod`, `shake_head`, `dance` | Light in the room, somebody near. It tells when somebody pats it |

They all have a camera, a loudspeaker and a screen. None of this is fixed: write "It has a gripper", and it gets one.

## A device that you describe

Choose **Custom device**, and describe yours: what it is, what is inside, and what it should do. A photo or a sketch helps.

> A greenhouse box with a pump, two fans and a sensor for the soil. It has an ESP32. It waters the plants when they are dry.

| What you get | |
| --- | --- |
| Its functions and sensors | `water`, `fan` and `soil_moisture`, or whatever fits your sentence |
| Its look | A model of your device, in the preview. The pump runs when it waters, and the fans turn |
| What it does by itself | The rule for dry plants |
| The program | For what is inside it: here a sketch for the ESP32 |

Not like yours yet? Say it: "Make it white, with a round window." **Undo** brings the last one back.

## Make something happen

- **Sensors**: open them above the preview, and change a value. Set the battery to 10, and your rule "Under 20 % battery,
  go to the charger" runs.
- **Events**: pat the companion, or put a person on the road.
- **What it [notices](senses.md)**: a baby that cries, ten squats, a thumb up. Press **Show me** on its card, or write "Show me
  ten squats": nobody has to do them.
- **Talk** to it, or write in the chat what it should do.

## From here to your own device

Press **Connect a device**: [by USB, by Bluetooth or with one line](boards.md). From then on the preview shows yours:

- **Live model**: it moves when your device moves, and shows the same face.
- **Its camera**: what it sees now.
- **Your camera**: your device itself, in front of the camera of this computer. The picture stays on the page.
- **Functions and sensors**: press **Run** beside a function, and your device does it.

Above the preview you go back to the simulator at any time, and your device waits meanwhile.

> [!NOTE]
> The simulator shows what your project decides, not how your motors behave. Something like Gazebo, MuJoCo or Webots does
> that, and your program may run in one of them, too: for Chrysty it is a device like any other.
