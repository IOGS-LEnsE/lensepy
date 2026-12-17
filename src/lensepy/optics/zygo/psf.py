# -*- coding: utf-8 -*-
"""*psf.py* file.

./models/psf.py contains PSFModel class to process the Point Spread Function of a wavefront.

.. note:: LEnsE - Institut d'Optique - version 1.0

.. moduleauthor:: Julien VILLEMEJANE (PRAG LEnsE) <julien.villemejane@institutoptique.fr>
.. moduleauthor:: Dorian MENDES (Promo 2026) <dorian.mendes@institutoptique.fr>
Creation : april/2025
"""
import numpy as np
from lensepy.images.conversion import resize_image_ratio
from scipy.ndimage import zoom

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from lensepy.optics.zygo.phase import PhaseModel

def process_statistics_surface(surface):
    # Process (Peak-to-Valley) and RMS
    PV = np.round(np.nanmax(surface) - np.nanmin(surface), 2)
    RMS = np.round(np.nanstd(surface), 2)
    return PV, RMS

class PSFModel:
    """Class to process the Point Spread Function of a wavefront
    """
    def __init__(self, phase: "PhaseModel"=None, wavefront=None, mask=None):
        """

        """
        self.phase: "PhaseModel" = phase
        self.perfect_psf = None
        self.psf_real = None
        self.perfect_psf_norm = None
        self.psf_real_norm = None
        self.pad_factor = 1
        self.f_number = 1
        self.wavelength = 632.8

        if self.phase is not None:
            self.wavefront = self.phase.get_unwrapped_phase()
            self.mask = self.phase.get_mask()
        else:
            self.wavefront = wavefront
            self.mask = mask

        self.complex_pupil = self._get_pupil_from_wavefront(self.wavefront, self.mask)
        self.N_size = self.complex_pupil.shape[0]
        self.complex_pupil_small = None

    def _get_pupil_from_wavefront(self, wavefront, mask=None):
        complex_pupil = np.zeros_like(wavefront, dtype=complex)
        if mask is not None:
            complex_pupil[mask] = np.exp(1j * wavefront[mask])
            complex_pupil = np.ma.masked_where(np.logical_not(mask), complex_pupil)
        else:
            complex_pupil = np.exp(1j * wavefront)
        return complex_pupil

    def _downsample_mean(self, A, new_shape, order=1):
        """
        Redimensionne une matrice 2D par interpolation.

        Parameters
        ----------
        A : np.ndarray
            Matrice 2D initiale.
        new_shape : tuple
            Dimensions souhaitées (ny, nx).
        order : int
            Ordre de l'interpolation :
            0 = plus proche voisin
            1 = bilinéaire
            3 = bicubique (par défaut SciPy)

        Returns
        -------
        np.ndarray
            Matrice redimensionnée.
        """
        ny, nx = new_shape
        A = np.asarray(A)
        if order not in (0, 1, 2, 3, 4, 5):
            raise ValueError("order doit être compris entre 0 et 5")
        zoom_factors = (
            ny / A.shape[0],
            nx / A.shape[1]
        )
        return zoom(A, zoom_factors, order=order)

    def get_psf_new(self, pad_factor=8, normalized=True, restart=False, psf_size=1024):
        """
        Return the result of the PSF calculation, for the wavefront and the perfect PSF (airy)
        :param pad_factor:  Zero padding factor
        :param normalized:  Normalize the PSF (True/False)
        :return:    2D real PSF, 2D perfect PSF, center, pad_factor
        """
        pass
        self.pad_factor = pad_factor
        center = psf_size // 2
        if self.complex_pupil is None:
            return None, None, 0, 0
        # Resize pupil
        surface = np.zeros((psf_size, psf_size), dtype=complex)
        size_surface_pad = psf_size // pad_factor
        wavefront = self.wavefront.copy()
        wavefront_new = self._downsample_mean(wavefront, (size_surface_pad, size_surface_pad))
        mask_new = self._downsample_mean(self.mask, (size_surface_pad, size_surface_pad))

        self.complex_pupil_small = np.zeros_like(wavefront_new, dtype=complex)
        self.complex_pupil_small[mask_new] = np.exp(1j * wavefront_new[mask_new])

        # Create final surface (resized)
        surface[center-size_surface_pad//2:center+size_surface_pad//2,
            center-size_surface_pad//2:center+size_surface_pad//2] = self.complex_pupil_small

        # Process PSF on new pupil
        self.psf_real = np.abs(np.fft.fftshift(np.fft.fft2(surface))) ** 2
        self.psf_real_norm = self.psf_real / self.psf_real.max()

        # Process perfect PSF (airy)
        if self.perfect_psf is None or restart is True:
            surface_perf = np.zeros((psf_size, psf_size), dtype=complex)
            perfect_phase = np.zeros((size_surface_pad, size_surface_pad), dtype=float)
            complex_pupil_small_perf = np.zeros_like(perfect_phase, dtype=complex)
            complex_pupil_small_perf[mask_new] = np.exp(1j * perfect_phase[mask_new])
            surface_perf[center - size_surface_pad // 2:center + size_surface_pad // 2,
                center - size_surface_pad // 2:center + size_surface_pad // 2] = complex_pupil_small_perf
            self.perfect_psf = np.abs(np.fft.fftshift(np.fft.fft2(surface_perf))) ** 2
            self.perfect_psf_norm = self.perfect_psf / self.perfect_psf.max()
        if normalized:
            return self.psf_real_norm, self.perfect_psf_norm, center, pad_factor
        else:
            return self.psf_real, self.perfect_psf, center, self.pad_factor

        return None, None, center, self.pad_factor

    def get_psf(self, pad_factor=8, normalized=True, restart=False):
        """
        Return the result of the PSF calculation, for the wavefront and the perfect PSF (airy)
        :param pad_factor:  Zero padding factor
        :param normalized:  Normalize the PSF (True/False)
        :return:    2D real PSF, 2D perfect PSF, center, pad_factor
        """
        self.pad_factor = pad_factor
        if self.complex_pupil is None:
            return None, None, 0, 0
        if self.complex_pupil is None:
            return
        center = self.pad_factor * self.N_size // 2
        half_width = self.pad_factor * self.N_size // 2
        if self.perfect_psf is None or restart is True:
            perfect_phase = np.zeros((self.N_size, self.N_size), dtype=float)
            perfect_complex_pupil = np.zeros_like(self.complex_pupil, dtype=complex)
            perfect_complex_pupil[self.mask] = np.exp(1j * perfect_phase[self.mask])
            U_padded_perfect = np.zeros((self.pad_factor * self.N_size, self.pad_factor * self.N_size), dtype=complex)
            U_padded_perfect[self.N_size // 2:self.N_size // 2 + self.N_size, self.N_size // 2:self.N_size // 2 + self.N_size] = perfect_complex_pupil
            self.perfect_psf = np.abs(np.fft.fftshift(np.fft.fft2(U_padded_perfect))) ** 2
            self.perfect_psf_norm = self.perfect_psf/self.perfect_psf.max()

        if self.complex_pupil is not None:
            U_padded = np.zeros((self.pad_factor * self.N_size, self.pad_factor * self.N_size), dtype=complex)
            U_padded[self.N_size // 2:self.N_size // 2 + self.N_size, self.N_size // 2:self.N_size // 2 + self.N_size] = self.complex_pupil
            self.psf_real = np.abs(np.fft.fftshift(np.fft.fft2(U_padded))) ** 2
            self.psf_real_norm = self.psf_real / self.psf_real.max()

            # Remove Padding
            x0 = center - center // self.pad_factor
            x1 = center + center // self.pad_factor
            self.psf_real = self.psf_real[x0:x1, x0:x1]
            self.perfect_psf = self.perfect_psf[x0:x1, x0:x1]
            self.psf_real_norm = self.psf_real_norm[x0:x1, x0:x1]
            self.perfect_psf_norm = self.perfect_psf_norm[x0:x1, x0:x1]

            #
            if normalized:
                return self.psf_real_norm, self.perfect_psf_norm, center, pad_factor
            else:
                return self.psf_real, self.perfect_psf, center, self.pad_factor
        return None, None, center, self.pad_factor

    def get_ftm(self, normalized=True):
        ftm_perfect = None
        if self.psf_real is not None:
            OTF = np.fft.fftshift(np.fft.fft2(self.psf_real))
            ftm = np.abs(OTF)
            if normalized:
                ftm /= ftm.max()
            if self.perfect_psf is not None:
                OTF_perfect = np.fft.fftshift(np.fft.fft2(self.perfect_psf))
                ftm_perfect = np.abs(OTF_perfect)
                if normalized:
                    ftm_perfect /= ftm_perfect.max()
            return ftm, ftm_perfect
        else:
            return None, None

    def get_circled_energy(self):
        yy, xx = np.indices(self.psf_real.shape)
        cx, cy = self.N_size // 2, self.N_size // 2
        rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        r_max = self.N_size // 2
        encircled_energy = [self.psf_real[rr <= rad].sum() for rad in range(r_max)]
        encircled_energy_perfect = [self.perfect_psf[rr <= rad].sum() for rad in range(r_max)]
        encircled_energy = np.array(encircled_energy)
        encircled_energy_perfect = np.array(encircled_energy_perfect)
        encircled_energy /= encircled_energy.max()
        encircled_energy_perfect /= encircled_energy_perfect.max()
        return encircled_energy, encircled_energy_perfect

    def get_strehl_ratio(self):
        strehl = self.psf_real.max() / self.perfect_psf.max()
        return strehl

    def get_wavefront(self):
        return self.wavefront

    def get_pupil(self, small=False):
        if small:
            return self.complex_pupil_small
        else:
            return self.complex_pupil

    def get_psf_real(self):
        return self.psf_real

    def get_mask(self):
        return self.mask

    def get_size(self):
        return self.N_size

    def get_wavelength(self):
        return self.wavelength

    def set_wavelength(self, wavelength):
        self.wavelength = wavelength

    def get_f_number(self):
        return self.f_number

    def set_f_number(self, f_number):
        self.f_number = f_number

    def generate_psf_ftm_axes(self, axis_type='lambda', unit='nm', domain='spatial'):
        """
        Generate axis of PSF and FTM with pad_factor.
        Les axes sont adaptés à la taille finale de l'image (après padding).

        Parameters:
        -----------
        psf_model : PSFModel
            Instance de la classe PSFModel contenant :
            - f_number (ouverture numérique)
            - wavelength (longueur d'onde)
            - N_size (taille de base de la pupille)
            - pad_factor (facteur de padding utilisé lors du calcul)
        axis_type : str, optional
            Type d'axe à générer:
            - 'lambda': axe en unités de lambda/D
            - 'physical': axe en unités physiques (nm, um, mm)
        unit : str, optional
            Unité physique pour l'axe (si axis_type='physical'):
            - 'nm' (nanomètres)
            - 'um' (micromètres)
            - 'mm' (millimètres)
        domain : str
            'spatial' pour PSF, 'frequential' pour FTM.

        Returns:
        --------
        tuple
            (x_axis, y_axis) : Les axes pour les plots 2D (PSF ou FTM)
            (x_axis_1d, y_axis_1d) : Les axes pour les plots 1D (profiles)
            unit_label : Label pour l'unité d'affichage
        """
        # Récupération des paramètres
        f_number = self.get_f_number()
        wavelength = self.get_wavelength()  # en nm (si non modifié)
        N_size = self.get_size()
        pad_factor = self.pad_factor

        # Taille finale de l'image après padding
        final_size = N_size * pad_factor

        # Calcul du nombre d'onde (k)
        k = 2 * np.pi / wavelength

        if axis_type == 'lambda':
            # Axes en unités de lambda/D (D = diamètre de pupille)

            # Calcul du facteur d'échelle pour l'axe
            # Le domaine spatial s'étend de -final_size/2 à +final_size/2 en pixels
            # La conversion en lambda/D dépend de la taille physique de la pupille

            # Taille physique de la pupille (D)
            # Approximation: D ≈ N_size * pixel_size (taille en pixels pondérée par l'échelle physique)
            # Mais comme on n'a pas d'échelle physique directe, on utilise f_number

            # Échelle spatiale: chaque pixel couvre un angle θ ≈ pixel_size / (f_number * wavelength)
            # En unités de lambda/D, un pixel couvre: (pixel_size * k) / (2π) = (1 / (f_number * 2)) pixels

            # Donc l'axe en lambda/D va de:
            extent_lambda_over_D = (final_size / 2) / (2 * f_number)

            x_axis = np.linspace(-extent_lambda_over_D, extent_lambda_over_D, final_size)
            y_axis = np.linspace(-extent_lambda_over_D, extent_lambda_over_D, final_size)

            # Pour les plots 1D, on garde la même échelle
            x_axis_1d = np.linspace(-extent_lambda_over_D, extent_lambda_over_D, final_size)
            y_axis_1d = np.linspace(0, 1, final_size)  # Pour l'énergie circlée

            unit_label = r"$(\lambda / D)$"

        elif axis_type == 'physical':
            # Axes en unités physiques (nm, um, mm)
            # Calcul de la taille physique d'un pixel

            # Taille physique de la pupille (D) - approximation
            # D = f_number * wavelength (en nm)
            D_nm = f_number * wavelength

            # Taille physique de l'image finale (en nm)
            image_size_physical_nm = (D_nm / N_size) * final_size

            # Taille physique d'un pixel
            pixel_size_nm = image_size_physical_nm / final_size

            x_axis = np.linspace(-image_size_physical_nm/2, image_size_physical_nm/2, final_size)
            y_axis = np.linspace(-image_size_physical_nm/2, image_size_physical_nm/2, final_size)

            # Pour les plots 1D
            x_axis_1d = np.linspace(-image_size_physical_nm/2, image_size_physical_nm/2, final_size)
            y_axis_1d = np.linspace(0, pixel_size_nm * final_size, final_size)

            # Conversion en unité demandée
            if unit == 'nm':
                x_axis, y_axis = x_axis, y_axis
                unit_label = "nm"
            elif unit == 'um':
                x_axis, y_axis = x_axis / 1000, y_axis / 1000
                unit_label = "µm"
            elif unit == 'mm':
                x_axis, y_axis = x_axis / 1e6, y_axis / 1e6
                unit_label = "mm"
            else:
                raise ValueError("unit doit être 'nm', 'um' ou 'mm'")

            # Mise à l'échelle correspondante pour les plots 1D
            if unit == 'um':
                x_axis_1d, y_axis_1d = x_axis_1d / 1000, y_axis_1d / 1000
            elif unit == 'mm':
                x_axis_1d, y_axis_1d = x_axis_1d / 1e6, y_axis_1d / 1e6

        else:
            raise ValueError("axis_type doit être 'lambda' ou 'physical'")

        if domain == 'frequential':
            # Calcul des fréquences spatiales
            NA = 1 / (2 * f_number)  # Ouverture numérique
            lambda_m = wavelength * 1e-9  # Conversion en mètres

            # Fréquence de Nyquist (en cycles/m)
            f_nyquist = NA / lambda_m

            # Taille finale de l'image en mètres
            D_m = f_number * lambda_m  # Taille physique de la pupille
            image_size_m = (D_m / N_size) * final_size

            # Fréquence d'échantillonnage (en cycles/m)
            delta_f = 1 / image_size_m

            # Axe fréquentiel (de -f_nyquist à +f_nyquist)
            extent_f = f_nyquist
            x_axis = np.linspace(-extent_f, extent_f, final_size)
            y_axis = np.linspace(-extent_f, extent_f, final_size)

            # Conversion en unités pratiques
            if unit == 'cycles/um':
                x_axis = x_axis * 1e6  # Conversion en cycles/µm
                y_axis = y_axis * 1e6
                unit_label = "cycles/µm"
            elif unit == 'cycles/mm':
                x_axis = x_axis * 1e3  # Conversion en cycles/mm
                y_axis = y_axis * 1e3
                unit_label = "cycles/mm"
            else:
                raise ValueError("Pour FTM, unit doit être 'cycles/um' ou 'cycles/mm'")

            # Pour les plots 1D
            x_axis_1d = np.linspace(0, extent_f * 1e6, final_size)  # Fréquences positives
            y_axis_1d = np.linspace(0, 1, final_size)  # Magnitude normalisée

        return (x_axis, y_axis), (x_axis_1d, y_axis_1d), unit_label


if __name__ == '__main__':
    import sys, os
    from matplotlib import pyplot as plt
    from lensepy.optics.zygo.dataset import DataSet
    from lensepy.optics.zygo.phase import PhaseModel
    from lensepy.optics.zygo.aberrations_simulation import SimulatedPhase
    from lensepy.optics.zygo.zernike_coefficients import Zernike

    def process_zernike(phase, nb_coeff=36):
        zernike_coeffs = Zernike(phase)
        zernike_coeffs.process_zernike_coefficient(0)
        for k in range(nb_coeff + 1):
            zernike_coeffs.process_zernike_coefficient(k)
        return zernike_coeffs

    def correction_phase(zernike, tilt=True, focus=True, coeffs=None):
        coeff_list = []
        coeff_list.append(0)
        if tilt:
            coeff_list.append(1)
            coeff_list.append(2)
        if focus:
            coeff_list.append(3)

        if coeffs is not None:
            _, phase = zernike.process_surface_correction_by_coeff(coeffs)
        else:
            _, phase = zernike.process_surface_correction_by_coeff(coeff_list)
        return phase

    coeffs = [0, 2, -1, 0, 0, 1, 0, 0, 0, 0,
              0, 0, 0, 0, 1, 0, 0, 0, 0, 0,
              0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
              0, 0, 0, 0, 0, 0]

    nb_of_images_per_set = 5
    file_path = '../../../../../lensepy-data/optics/zygo/test3.mat'
    data_set = DataSet()
    data_set.load_images_set_from_file(file_path)
    data_set.load_masks_from_file(file_path)

    phase_test = PhaseModel(data_set)
    '''
    phase_test = SimulatedPhase()
    phase_test.set_coefficients(coeffs)
    '''

    ## Test class
    phase_test.prepare_data(coeffs)
    phase_test.process_data()
    '''
    if phase_test.process_wrapped_phase():
        print('Wrapped Phase OK')
    wrapped = phase_test.get_wrapped_phase()
    if wrapped is not None:
        plt.figure()
        plt.imshow(wrapped.T, cmap='gray')
    '''
    if phase_test.process_unwrapped_phase():
        print('Unwrapped Phase OK')
    unwrapped = phase_test.get_unwrapped_phase()

    if unwrapped is not None:
        plt.figure()
        plt.imshow(unwrapped, cmap='gray')
        plt.colorbar()

    # Test class
    wf = phase_test.get_unwrapped_phase()
    mask = phase_test.get_mask()


    # Correction
    zernike = process_zernike(phase_test)
    new_wf = correction_phase(zernike)

    psf = PSFModel(wavefront=new_wf, mask=mask)
    #psf_disp, psf_perfect, center, pad = psf.get_psf_new(normalized=False, pad_factor=8)
    psf_disp, psf_perfect, center, pad = psf.get_psf(normalized=False, pad_factor=8)
    wf = psf.get_wavefront()

    strehl_r = psf.get_strehl_ratio()
    print(f'Strehl = {strehl_r}')

    '''
    pup = psf.get_pupil()
    plt.figure()
    plt.imshow(np.abs(pup), cmap='gray')
    plt.title('Normal Pupil')
    plt.colorbar()
    pup_s = psf.get_pupil(small=True)
    plt.figure()
    plt.imshow(np.abs(pup_s), cmap='gray')
    plt.title('Small Pupil')
    plt.colorbar()

    plt.figure()
    plt.imshow(wf, cmap='gray')
    plt.colorbar()
    plt.title('Wavefront down')

    '''
    plt.figure()
    plt.imshow(np.abs(psf_perfect), cmap='gray')
    plt.axhline(y=psf_perfect.shape[1]//2, color='r', linestyle='-', linewidth=2)
    plt.axvline(x=psf_perfect.shape[0]//2, color='r', linestyle='-', linewidth=2)
    plt.colorbar()
    plt.title('PSF surface PERFECT')

    plt.figure()
    plt.imshow(np.abs(psf_disp), cmap='gray')
    plt.axhline(y=psf_disp.shape[1] // 2, color='r', linestyle='-', linewidth=2)
    plt.axvline(x=psf_disp.shape[0] // 2, color='r', linestyle='-', linewidth=2)
    plt.colorbar()
    plt.title('PSF surface REAL')

    psf_slice_r = psf_disp[psf_disp.shape[1] // 2, :]
    psf_slice_p = psf_perfect[psf_disp.shape[1]//2, :]
    center = psf_slice_r.shape[0] // 2
    step = 50
    plt.figure()
    plt.plot(psf_slice_r[center-step:center+step], label='real PSF')
    plt.plot(psf_slice_p[center-step:center+step], label='psf')
    plt.title('PSF slice')
    plt.legend()

    (x_axis, y_axis), (x_axis_1d, y_axis_1d), unit_label = psf.generate_psf_ftm_axes()
    print(x_axis)


    '''
    circled, circled_ok = psf.get_circled_energy()

    plt.figure()
    plt.plot(circled)
    plt.plot(circled_ok)
    '''
    # Test
    '''
    from lensepy.utils import downsample_array
    wf = downsample_array(wf, 4)
    mask = downsample_array(mask, 4)
    mask = mask > 0
    '''

    '''
    psf = PSFModel(wavefront=wf, mask=mask)
    psf_disp, psf_perfect, center, pad = psf.get_psf(normalized=False)


    plt.figure()
    plt.imshow(psf_disp, cmap='gray')
    plt.colorbar()
    plt.title('PSF surface')
    '''
    '''
    plt.figure()
    for factor in [2, 4, 8, 32]:
        psf_disp, psf_perfect, center, pad = psf.get_psf(normalized=False, pad_factor=factor)
        psf_slice = psf_disp[psf_disp.shape[1] // 2, :]
        plt.plot(psf_slice, label=f'factor={factor}')
    plt.legend()
    '''
    plt.show()