import { shortSource } from "./runList";

describe("shortSource", () => {
  it("camera <ip> for RTSP links, else the file name of a / or \\ path", () => {
    expect(shortSource("rtsp://admin:***@192.168.1.64:554/h264/ch1/main")).toBe("camera 192.168.1.64");
    expect(shortSource("DATA/eval/fire/clip_40.mp4")).toBe("clip_40.mp4");
    expect(shortSource("D:\\video\\bep.mp4")).toBe("bep.mp4");
    expect(shortSource("camera_192.168.1.64")).toBe("camera_192.168.1.64");
  });
});
