from chrysty import Product

robot = Product("A home robot with wheels")
robot.hears()  # with its microphone
robot.speaks()  # with its loudspeaker


@robot.can("Drive to a room: kitchen, living room or bedroom")
def drive(room):
    print("Driving to the", room)  # your own code: wheels.go_to(room)


@robot.reads("Battery left, in %")
def battery():
    return 82  # your own code: power.level()


robot.start()
