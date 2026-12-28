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


## Capture devices and webcams in the unified desk

Any USB camera or HDMI capture stick is found while the desk runs, plugged in at any time. There are two ways to use it:

- **As the camera.** The video `camera` and the shader channel `//! iChannel0 = camera` are the camera chosen in the **Camera** panel, turned, cropped, graded and with people cut out. This is what the camera looks use. See [Camera](../docs/MANUAL.md#camera-people-on-the-wall).
- **As it comes.** The video `captura<N>` (for example `captura0` for `/dev/video0`) is the picture of that device, untouched. Deck A or B in **live** mode: `video = captura0`. A shader channel: `ch0 = video:captura0` (also `ch1`..`ch3`).

Both can use the same device at once: one ffmpeg process reads it. The desk asks the device which modes it has and takes MJPEG close to 480 rows at 25 or 30 fps (720 rows with **fine** in `camera.json`). The frames go to the GPU as they leave the decoder, in YUV; colour, key and movement are worked out there. Four seconds after nothing uses the device, it is let go. If it is unplugged or stops, the desk tries again every 2 s and the show goes on.

The audio of a capture stick arrives as a separate ALSA card; it is not mixed with the video.

Measured on the Pi 4 with an MS2109 before the picture took this path (256 pixels wide, converted by the CPU): about 24 decoded fps, 6.6 ms per frame with the live deck and 9.9 ms with a shader that uses the capture as a channel, against a 40 ms budget. The present path has not been measured there yet.
