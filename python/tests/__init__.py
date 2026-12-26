import os

# A program without a code looks for the Studio on this computer first. When a test goes wrong, that mustn't be the one that
# somebody really works in: at this address nobody listens. A test that wants a Studio says where its own one is.
os.environ["CHRYSTY_STUDIO"] = "http://127.0.0.1:9"
