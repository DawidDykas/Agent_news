@ECHO OFF
REM Delegate to the repository-level build script.
call "%~dp0..\make.bat" %*
