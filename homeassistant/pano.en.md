# Dashboard: live view, PTZ and settings

**English** | [Türkçe](pano.md)

Low-latency video with PTZ arrows on the picture, and a settings block that folds away under each camera.
The video is passed through without transcoding; only the audio is converted.

## 1. Video
1. Install the **go2rtc** app/add-on and add the streams from [go2rtc.ornek.yaml](go2rtc.ornek.yaml). Set a password.
2. Install the [WebRTC Camera](https://github.com/AlexxIT/WebRTC) integration and use **`http://localhost:1984/`** as its go2rtc
   address. go2rtc does not ask local connections for the password. With the LAN address the card fails with `401`.

## 2. Dashboard
1. Create a toggle helper named `Camera 1 settings` (→ `input_boolean.camera_1_settings`). It remembers whether the settings are
   open, so they open on every device at once.
2. Create a dashboard, open the raw configuration editor and put
   [pano_kamera_bolumu.en.yaml](pano_kamera_bolumu.en.yaml) under `views:` as one list item.

## 3. More cameras
Give each camera its own `NAME` in `mqtt.conf`. HA builds the entity names from it: `Aqara Camera E1 2` becomes
`switch.aqara_camera_e1_2_image_flip`. Then copy the `- type: grid` section and change the heading, the stream name, the helper
and the entity prefix.

## 4. Different cameras for different users
HA dashboards can be limited to administrators, but not to a single user. Two dashboards work well:

| Dashboard | Setting | Content |
|---|---|---|
| All cameras | *Admin only* on | every camera, with settings |
| Cameras | *Admin only* off | the shared cameras, without the settings block |

This hides cameras in the interface. It is not a permission system: entities can still show up elsewhere in HA. Set a go2rtc
password and turn on *Block LAN access* so that the streams cannot be opened directly.
