# OVHcloud Serverless examples

Run code without managing servers: OVHcloud Serverless starts instances when requests arrive and scales back to zero when they stop.

| Example | What it is | Used as |
|---|---|---|
| [hello-container](./hello-container) | A container image: one Python file, a page in a browser, JSON with `curl` | The image prefilled in the console and the container quickstart of the documentation |
| [hello-function](./hello-function) | The same hello world as a function, in `node20` and `python3.12` | The code of the function quickstart of the documentation |

Container or function?

- **Container**: you bring an image, the platform runs it. Any language, any dependency, you build and publish the image.
- **Function**: you bring the code, the platform builds and runs it on a managed runtime. No image, no port, no server code.
