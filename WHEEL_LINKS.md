# KubeDeck — Direct Wheel (`.whl`) Download Links (Windows x64)

All direct `files.pythonhosted.org` `.whl` links for **KubeDeck** and its transitive (peer) dependencies.

## 1. Universal / `abi3` Wheels (work on Python 3.10 – 3.14, `win_amd64`)

| Package | Version | Direct `.whl` Link | Size |
| :--- | :--- | :--- | :--- |
| **PySide6_Essentials** | 6.12.1 | https://files.pythonhosted.org/packages/6f/f0/8db372b4730d9a847edd7c1007f23a468e5ee529a322a2e7d26fc788186f/pyside6_essentials-6.12.1-cp310-abi3-win_amd64.whl | 78.1 MB |
| **shiboken6** | 6.12.1 | https://files.pythonhosted.org/packages/d7/6e/afda9ab9c5a148af65ac154815b1a857407e35c3b9a629bf08bceb308ff2/shiboken6-6.12.1-cp310-abi3-win_amd64.whl | 1.2 MB |
| **paramiko** | 5.1.0 | https://files.pythonhosted.org/packages/13/45/fa0e8d70cb25d2dae06bc238e580a84834f6ca53a4e2408cccc19a78db7b/paramiko-5.1.0-py3-none-any.whl | 207 KB |
| **bcrypt** | 5.1.0 | https://files.pythonhosted.org/packages/81/51/1bdc534261dcf82057a9918077542e1ada017df96edaa68ae265f57092a6/bcrypt-5.1.0-cp39-abi3-win_amd64.whl | 143 KB |
| **cryptography** | 50.0.2 | https://files.pythonhosted.org/packages/9a/4f/adfc442765721292fff86d314ce385d3249d22db42295c0dd057727b60f3/cryptography-50.0.2-cp311-abi3-win_amd64.whl | 3.6 MB |
| **cryptography** *(Python 3.10)* | 50.0.2 | https://files.pythonhosted.org/packages/f6/b6/a1faf3a27ae9405fb34b1713cc73b2d8a26b04d5c561578fa2e6ef3e5bb9/cryptography-50.0.2-cp39-abi3-win_amd64.whl | 3.7 MB |
| **PyNaCl** | 1.6.2 | https://files.pythonhosted.org/packages/41/ad/334600e8cacc7d86587fe5f565480fde569dfb487389c8e1be56ac21d8ac/pynacl-1.6.2-cp38-abi3-win_amd64.whl | 234 KB |
| **invoke** | 3.0.3 | https://files.pythonhosted.org/packages/5a/de/bbc12563bbf979618d17625a4e753ff7a078523e28d870d3626daa97261a/invoke-3.0.3-py3-none-any.whl | 157 KB |
| **pycparser** | 3.12 | https://files.pythonhosted.org/packages/b6/ae/315bbeee126a769cbde43cf4908acb4b40408d8bf8bbf334dd7368d8dadf/pycparser-3.12-py3-none-any.whl | 61 KB |

## 2. Python-Version-Specific Wheels (pick the ONE matching your org's `python --version`)

### `PyYAML==6.0.3`
- **Python 3.14 (`cp314`)**: https://files.pythonhosted.org/packages/23/20/bb6982b26a40bb43951265ba29d4c246ef0ff59c9fdcdf0ed04e0687de4d/pyyaml-6.0.3-cp314-cp314-win_amd64.whl
- **Python 3.13 (`cp313`)**: https://files.pythonhosted.org/packages/97/c9/39d5b874e8b28845e4ec2202b5da735d0199dbe5b8fb85f91398814a9a46/pyyaml-6.0.3-cp313-cp313-win_amd64.whl
- **Python 3.12 (`cp312`)**: https://files.pythonhosted.org/packages/86/bf/899e81e4cce32febab4fb42bb97dcdf66bc135272882d1987881a4b519e9/pyyaml-6.0.3-cp312-cp312-win_amd64.whl
- **Python 3.11 (`cp311`)**: https://files.pythonhosted.org/packages/da/e3/ea007450a105ae919a72393cb06f122f288ef60bba2dc64b26e2646fa315/pyyaml-6.0.3-cp311-cp311-win_amd64.whl
- **Python 3.10 (`cp310`)**: https://files.pythonhosted.org/packages/2a/fa/926c003379b19fca39dd4634818b00dec6c62d87faf628d1394e137354d4/pyyaml-6.0.3-cp310-cp310-win_amd64.whl

### `cffi==2.1.1`
- **Python 3.14 (`cp314`)**: https://files.pythonhosted.org/packages/a7/06/1c3e01e3ba14c39f6d10bfbac52753b7e22259e38088e5cfe1d704918690/cffi-2.1.1-cp314-cp314-win_amd64.whl
- **Python 3.13 (`cp313`)**: https://files.pythonhosted.org/packages/60/a6/8b149b2c3f2e11aaa1618ef64500b45f50f22c57a977a4dff1aff1f91042/cffi-2.1.1-cp313-cp313-win_amd64.whl
- **Python 3.12 (`cp312`)**: https://files.pythonhosted.org/packages/d9/79/615cc094e2fb508cade7de88d3b4f6c4ec2bab695c97bce9153dc65aadf5/cffi-2.1.1-cp312-cp312-win_amd64.whl
- **Python 3.11 (`cp311`)**: https://files.pythonhosted.org/packages/73/c0/77ba02423c2f7d7091143c45cd49e0e6575c4c1967394bb542bd923a9b74/cffi-2.1.1-cp311-cp311-win_amd64.whl
- **Python 3.10 (`cp310`)**: https://files.pythonhosted.org/packages/ba/0b/644a2ec1a4eaba49c2939410bb1eb1d25b09d6d0582f5d2f95c537043725/cffi-2.1.1-cp310-cp310-win_amd64.whl

## 3. Offline Install Command

Put all downloaded `.whl` files into a folder called `wheels\` next to `main.py`, then run:

```powershell
python -m pip install --no-index --find-links=wheels wheels\*.whl
```

> **Note:** If you only want to use system OpenSSH (`ssh.exe`) instead of `paramiko`, you only need:
> `shiboken6`, `PySide6_Essentials`, and `PyYAML`.
> `paramiko` and its peer dependencies (`bcrypt`, `cryptography`, `cffi`, `pycparser`, `invoke`, `PyNaCl`) enable built-in SSH password auth and in-process tunneling.

## 4. SHA-256 Checksums

```text
pyside6_essentials-6.12.1-cp310-abi3-win_amd64.whl  b5b31abbf2d5c64e8b756d81b198744ef62b0a3c47f0e33ca87523fdd369a9ea
shiboken6-6.12.1-cp310-abi3-win_amd64.whl           2f1946526681a6b18c5cb9bc3dd40c30d1eb1e074d5ae092ab05ecdd9b50b8ff
paramiko-5.1.0-py3-none-any.whl                     d9fe6d67a9d0bbf3eb85b051d26ab850b678c02d060f32915b944e5ca6d0d9e1
bcrypt-5.1.0-cp39-abi3-win_amd64.whl                d9e79c79748f58817e1b74dcf9b6d838b6079e4b6a5065bb8a2dd8dcc4e62629
cryptography-50.0.2-cp311-abi3-win_amd64.whl        7afa5a6602a9f29af1f3a2965f831bae7c9d5d597b7cbb716d41ab3b7d89879c
cryptography-50.0.2-cp39-abi3-win_amd64.whl         4e81d95e5bafc2d6e34e4bed780e53e4d5b9a2f928573428aa4d35fbec1eb0de
pynacl-1.6.2-cp38-abi3-win_amd64.whl                62985f233210dee6548c223301b6c25440852e13d59a8b81490203c3227c5ba0
invoke-3.0.3-py3-none-any.whl                       f11327165e5cbb89b2ad1d88d3292b5113332c43b8553b494da435d6ec6f5053
pycparser-3.12-py3-none-any.whl                     a076f3f489b39b43ed13563a1dafe42447445bec2e294154ec5c57fcdda4c85e
pyyaml-6.0.3-cp314-cp314-win_amd64.whl              4a2e8cebe2ff6ab7d1050ecd59c25d4c8bd7e6f400f5f82b96557ac0abafd0ac
pyyaml-6.0.3-cp313-cp313-win_amd64.whl              79005a0d97d5ddabfeeea4cf676af11e647e41d81c9a7722a193022accdb6b7c
pyyaml-6.0.3-cp312-cp312-win_amd64.whl              5fcd34e47f6e0b794d17de1b4ff496c00986e1c83f7ab2fb8fcfe9616ff7477b
pyyaml-6.0.3-cp311-cp311-win_amd64.whl              9f3bfb4965eb874431221a3ff3fdcddc7e74e3b07799e0e84ca4a0f867d449bf
pyyaml-6.0.3-cp310-cp310-win_amd64.whl              bdb2c67c6c1390b63c6ff89f210c8fd09d9a1217a465701eac7316313c915e4c
cffi-2.1.1-cp314-cp314-win_amd64.whl                3222ba5d678f80a030e6afbcc33dc1ae5cb45facabb61cee2c7016b8432fde48
cffi-2.1.1-cp313-cp313-win_amd64.whl                1aa5645c30469b09530c4ebca77ebf8f17618293c58f8549cb1a543a50236e7d
cffi-2.1.1-cp312-cp312-win_amd64.whl                f53e442b08449d42821fa4a4fba000095af9f62742a500f978a9f557ec44339a
cffi-2.1.1-cp311-cp311-win_amd64.whl                42f6930c31dc7f50732c9ae793c2786c7b6b044195967bbdde40bb9be81c4cc0
cffi-2.1.1-cp310-cp310-win_amd64.whl                a48d62ab9d6f4f98c983223a547af44be6ca3691074c31cecced6facd3ba2dc1
```
