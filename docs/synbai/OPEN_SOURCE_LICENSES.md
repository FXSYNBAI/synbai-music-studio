# Synbai Music Studio - Open-Source Licenses

Status: release draft, 2026-11-30. **Legal and final-SBOM review required.**
This file does not replace license files or NOTICE files shipped by upstream
components.

## ACE-Step 1.5 - MIT License (verbatim)

Copyright (c) 2026 ACEStep

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

Source: https://github.com/ACE-Step/ACE-Step-1.5

## nano-vllm

The bundled source at `acestep/third_parts/nano-vllm` is declared MIT and has
its authoritative text in `acestep/third_parts/nano-vllm/LICENSE`. That notice
must be copied verbatim into the release license directory.

## Apache-2.0 components

The final package must include the complete Apache License 2.0 text and each
upstream NOTICE file for applicable components, including Transformers,
Diffusers, Accelerate, PEFT, Gradio, Lightning, TensorBoard, Qwen-derived
components and ACE-Step model implementation files carrying Apache headers.
Authoritative text: https://www.apache.org/licenses/LICENSE-2.0

## Other license families

The final locked SBOM must link every distributed file to its exact license
text. At minimum the release license directory must preserve the applicable
BSD, MIT, MIT-CMU, MPL-2.0, LGPL-2.1-or-later, LGPL-3.0, Matplotlib and Python
license texts and notices. Metadata labels alone are insufficient evidence.

## Release gate

Before packaging, generate the SBOM from the exact installer staging folder,
collect license/NOTICE files from each installed distribution, compare it with
`THIRD_PARTY_NOTICES.md`, and block release on unknown or missing licenses.

