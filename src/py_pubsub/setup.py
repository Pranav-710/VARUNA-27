from glob import glob

from setuptools import find_packages, setup

package_name = 'py_pubsub'
commands = {
    'dashboard': 'app',
    'camfeed_idmo': 'camfeed_idmo',
    'camfeed_auto': 'camfeed_auto',
    'camfeed_recon': 'camfeed_recon',
    'camfeed_abex': 'camfeed_abex',
    'campub': 'camfeed',
    'color_detect': 'color_detect',
    'camsub': 'camsub',
    'camfinal': 'camfeed_final',
    'esp32rst': 'esp32_rst',
    'esp32rst1': 'esp32_rst1',
    'esp32rst2': 'esp32_rst2',
    'esp32rst3': 'esp32_rst3',
    'esp32rst4': 'esp32_rst4',
}

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/templates', glob('py_pubsub/templates/*.html')),
    ],
    install_requires=['setuptools'],
    zip_safe=False,
    maintainer='rover',
    maintainer_email='rover@todo.todo',
    description='NUC camera streams, science dashboard and serial reset utilities.',
    license='TODO: License declaration',
    extras_require={'test': ['pytest']},
    entry_points={'console_scripts': [
        f'{name} = py_pubsub.{module}:main' for name, module in commands.items()
    ]},
)
