# USB capture device in the rundown

Connect the HDMI output of the source to a USB Video Class capture device and plug the capture device into the Pi. The Pi's micro-HDMI output feeds the projector.

1. On the Pi, find the capture node and the modes it advertises. The `v4l-utils` package provides these commands.
   ```sh
   v4l2-ctl --list-devices
   v4l2-ctl --device=/dev/video0 --list-formats-ext
   ```
2. In the video UI, create a cue and choose **USB capture device**. Enter the node number, for example `0` for `/dev/video0`. Save the project.
3. Turn on **Blackout**, select the cue and press **GO**. Turn off blackout to show the input. **Stop** releases the device.

The player requests MJPEG video at 640 × 480 and 25 fps. Check that mode in the device's format list, the access permission for the desk user, and that no other application has the camera open. The capture is image only. To keep sound in sync, use the event's audio path.

The same output and the same mpv process serve the active clip, scene or capture device. One RGB capture frame takes about 900 KiB. Total memory also includes the driver queues, the decoded frames and GPU composition. During a rehearsal with the real capture device, measure memory with `free -h` and `ps -C mpv -o pid,rss,cmd`, and also check the latency from the source to the projector. [FFmpeg V4L2 input](https://ffmpeg.org/ffmpeg-devices.html#video4linux2_002c-v4l2)


## Capture device as a video in the unified desk

The unified desk treats the capture device as one more video, named `captura<N>` (for example `captura0` for `/dev/video0`). It is detected automatically at startup through sysfs and appears in the video lists.

- Deck A or B in **live** mode: parameter `video = captura0`.
- A shader channel: `ch0 = video:captura0` (also `ch1`..`ch3`), to run the input through any effect.

It needs ffmpeg, requests MJPEG 640 × 480 at 25 fps and, if the device disconnects, retries every 2 s without stopping the show. Measured on the Pi 4 with an MS2109: about 24 decoded fps, 6.6 ms per frame with the live deck and 9.9 ms with a shader that uses the capture as a channel, against a 40 ms budget. The capture device's audio arrives as a separate ALSA card; it is not mixed with the video.
